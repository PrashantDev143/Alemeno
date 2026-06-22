import uuid
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models.job import Job, JobStatus
from app.models.transaction import Transaction
from app.schemas.job import (
    JobCreatedResponse,
    JobListItem,
    JobListResponse,
    JobStatusResponse,
    SummaryBrief,
    SummaryFull,
)
from app.schemas.transaction import TransactionOut
from app.utils.csv_parser import validate_and_parse_csv
from app.worker.tasks import process_job

router = APIRouter()

REQUIRED_COLUMNS = {"txn_id", "date", "merchant", "amount", "currency", "status", "account_id"}


@router.post("/upload", response_model=JobCreatedResponse, status_code=202)
async def upload_csv(file: UploadFile = File(...), db: AsyncSession = Depends(get_db)):
    if not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only CSV files are accepted.")

    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    try:
        row_count = validate_and_parse_csv(raw_bytes, REQUIRED_COLUMNS)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    job = Job(filename=file.filename, status=JobStatus.pending, row_count_raw=row_count)
    db.add(job)
    await db.commit()
    await db.refresh(job)

    process_job.delay(str(job.id), raw_bytes.decode("utf-8", errors="replace"))

    return JobCreatedResponse(
        job_id=job.id,
        status=job.status,
        filename=job.filename,
        created_at=job.created_at,
    )


@router.get("/{job_id}/status", response_model=JobStatusResponse)
async def get_job_status(job_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Job).options(selectinload(Job.summary)).where(Job.id == job_id)
    )
    job = result.scalar_one_or_none()
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")

    summary_brief = None
    if job.status == JobStatus.completed and job.summary:
        summary_brief = SummaryBrief.model_validate(job.summary)

    return JobStatusResponse(
        job_id=job.id,
        status=job.status,
        filename=job.filename,
        row_count_raw=job.row_count_raw,
        row_count_clean=job.row_count_clean,
        error_message=job.error_message,
        created_at=job.created_at,
        completed_at=job.completed_at,
        summary=summary_brief,
    )


@router.get("/{job_id}/results")
async def get_job_results(job_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Job)
        .options(selectinload(Job.transactions), selectinload(Job.summary))
        .where(Job.id == job_id)
    )
    job = result.scalar_one_or_none()
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    if job.status != JobStatus.completed:
        raise HTTPException(status_code=409, detail=f"Job is not completed yet (status={job.status}).")

    transactions = [TransactionOut.model_validate(t) for t in job.transactions]
    anomalies = [t for t in transactions if t.is_anomaly]

    category_breakdown: dict[str, Decimal] = {}
    for t in transactions:
        label = t.llm_category or t.category
        category_breakdown[label] = category_breakdown.get(label, Decimal("0")) + t.amount

    summary_out = SummaryFull.model_validate(job.summary) if job.summary else None

    return {
        "job": {
            "id": str(job.id),
            "filename": job.filename,
            "status": job.status,
            "row_count_raw": job.row_count_raw,
            "row_count_clean": job.row_count_clean,
            "created_at": job.created_at,
            "completed_at": job.completed_at,
        },
        "transactions": transactions,
        "anomalies": anomalies,
        "category_breakdown": {k: float(v) for k, v in category_breakdown.items()},
        "summary": summary_out,
    }


@router.get("", response_model=JobListResponse)
async def list_jobs(
    status: JobStatus | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    query = select(Job)
    count_query = select(func.count()).select_from(Job)

    if status:
        query = query.where(Job.status == status)
        count_query = count_query.where(Job.status == status)

    total_result = await db.execute(count_query)
    total = total_result.scalar_one()

    offset = (page - 1) * limit
    jobs_result = await db.execute(query.order_by(Job.created_at.desc()).offset(offset).limit(limit))
    jobs = jobs_result.scalars().all()

    return JobListResponse(
        total=total,
        page=page,
        limit=limit,
        items=[
            JobListItem(
                job_id=j.id,
                filename=j.filename,
                status=j.status,
                row_count_raw=j.row_count_raw,
                created_at=j.created_at,
            )
            for j in jobs
        ],
    )

