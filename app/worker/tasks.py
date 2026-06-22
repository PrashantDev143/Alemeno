import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import settings
from app.models.job import Job, JobStatus
from app.models.summary import JobSummary, RiskLevel
from app.models.transaction import Transaction
from app.services.anomaly import detect_anomalies
from app.services.cleaner import clean_transactions
from app.services.llm import classify_uncategorised, generate_narrative_summary
from app.worker.celery_app import celery_app

log = logging.getLogger(__name__)

sync_db_url = settings.SYNC_DATABASE_URL

_engine = create_engine(sync_db_url, pool_pre_ping=True)
SyncSession = sessionmaker(bind=_engine)


def _set_status(session: Session, job: Job, status: JobStatus) -> None:
    job.status = status
    session.commit()


@celery_app.task(name="process_job", bind=True, max_retries=0)
def process_job(self, job_id: str, csv_text: str) -> None:

    with SyncSession() as session:
        job: Job = session.get(Job, job_id)
        if job is None:
            log.error("process_job: job %s not found", job_id)
            return

        try:
            # Step 1: Clean
            _set_status(session, job, JobStatus.processing)
            cleaning = clean_transactions(csv_text)
            log.info("Job %s: cleaned %d/%d rows", job_id, cleaning.clean_count, cleaning.raw_count)

            # Step 2: Anomaly detection
            annotated = detect_anomalies(cleaning.rows)

            # Step 3: LLM category classification
            llm_categories = classify_uncategorised(cleaning.rows)

            # Step 4: LLM narrative summary
            anomalies_only = [(row, reason) for row, reason in annotated if reason]
            narrative_data = generate_narrative_summary(
                cleaning.rows,
                anomaly_count=len(anomalies_only),
                anomaly_reasons=annotated,
            )

            # Step 5: Persist
            txn_records: list[Transaction] = []
            for idx, (row, anomaly_reason) in enumerate(annotated):
                key = row.txn_id or f"idx-{idx}"
                raw_cat = llm_categories.get(key)
                llm_failed = raw_cat == "__FAILED__"
                llm_cat = None if llm_failed or raw_cat is None else raw_cat

                txn_records.append(
                    Transaction(
                        id=str(uuid.uuid4()),
                        job_id=job_id,
                        txn_id=row.txn_id,
                        date=row.date,
                        merchant=row.merchant,
                        amount=row.amount,
                        currency=row.currency,
                        status=row.status,
                        category=row.category,
                        account_id=row.account_id,
                        is_anomaly=anomaly_reason is not None,
                        anomaly_reason=anomaly_reason,
                        llm_category=llm_cat,
                        llm_raw_response=None,
                        llm_failed=llm_failed,
                    )
                )

            session.bulk_save_objects(txn_records)

            risk_raw = narrative_data.get("risk_level", "low")
            risk_level = RiskLevel(risk_raw) if risk_raw in RiskLevel._value2member_map_ else RiskLevel.medium

            summary = JobSummary(
                id=str(uuid.uuid4()),
                job_id=job_id,
                total_spend_inr=narrative_data.get("total_spend_inr", 0.0),
                total_spend_usd=narrative_data.get("total_spend_usd", 0.0),
                top_merchants=narrative_data.get("top_merchants", []),
                anomaly_count=len(anomalies_only),
                narrative=narrative_data.get("narrative", "LLM summary unavailable."),
                risk_level=risk_level,
            )
            session.add(summary)

            job.status = JobStatus.completed
            job.row_count_clean = cleaning.clean_count
            job.completed_at = datetime.now(timezone.utc)
            session.commit()
            log.info("Job %s completed successfully.", job_id)

        except Exception as exc:
            log.exception("Job %s failed: %s", job_id, exc)
            job.status = JobStatus.failed
            job.error_message = str(exc)
            session.commit()