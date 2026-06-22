import json
import logging
import time
from collections import defaultdict
from decimal import Decimal

import google.generativeai as genai

from app.config import settings
from app.services.cleaner import CleanedRow

log = logging.getLogger(__name__)

VALID_CATEGORIES = {
    "Food", "Shopping", "Travel", "Transport",
    "Utilities", "Cash Withdrawal", "Entertainment", "Other",
}

_model_classify: genai.GenerativeModel | None = None
_model_narrative: genai.GenerativeModel | None = None


def _get_models() -> tuple[genai.GenerativeModel, genai.GenerativeModel]:
    global _model_classify, _model_narrative
    if _model_classify is None:
        genai.configure(api_key=settings.GEMINI_API_KEY)
        _model_classify = genai.GenerativeModel(
            "gemini-1.5-flash",
            generation_config={"temperature": 0.2},
        )
        _model_narrative = genai.GenerativeModel(
            "gemini-1.5-flash",
            generation_config={"temperature": 0.7},
        )
    return _model_classify, _model_narrative


def _call_with_retry(model: genai.GenerativeModel, prompt: str, max_retries: int = 3) -> str:
    """Exponential backoff retry; raises on exhaustion."""
    for attempt in range(max_retries):
        try:
            response = model.generate_content(prompt)
            return response.text
        except Exception as exc:
            if attempt == max_retries - 1:
                raise
            wait = 2 ** attempt
            log.warning("LLM call failed (attempt %d/%d): %s. Retrying in %ds.", attempt + 1, max_retries, exc, wait)
            time.sleep(wait)
    raise RuntimeError("unreachable")


def _safe_parse_json(text: str) -> dict | list | None:
    # Strip markdown fences if model ignores the instruction
    text = text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        text = "\n".join(lines[1:-1] if lines[-1] == "```" else lines[1:])
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return None


def classify_uncategorised(rows: list[CleanedRow]) -> dict[str, str]:
    """
    Returns mapping txn_id -> llm_category for rows where category == 'Uncategorised'.
    Falls back gracefully per batch.
    """
    model, _ = _get_models()
    targets = [r for r in rows if r.category == "Uncategorised"]
    results: dict[str, str] = {}

    for i in range(0, len(targets), 10):
        batch = targets[i : i + 10]
        batch_data = [
            {"txn_id": r.txn_id or f"idx-{i+j}", "merchant": r.merchant, "amount": str(r.amount), "currency": r.currency}
            for j, r in enumerate(batch)
        ]
        prompt = (
            "You are a financial transaction classifier. "
            "Classify each transaction into exactly one of these categories: "
            f"{', '.join(sorted(VALID_CATEGORIES))}.\n\n"
            "Input transactions:\n"
            f"{json.dumps(batch_data, indent=2)}\n\n"
            'Respond ONLY with valid JSON array, no markdown, no explanation: '
            '[{"txn_id": "...", "category": "..."}]'
        )

        raw_response = None
        try:
            raw_response = _call_with_retry(model, prompt)
            parsed = _safe_parse_json(raw_response)
            if not isinstance(parsed, list):
                raise ValueError("Expected JSON array")
            for item in parsed:
                tid = item.get("txn_id")
                cat = item.get("category", "Other")
                if cat not in VALID_CATEGORIES:
                    cat = "Other"
                if tid:
                    results[tid] = cat
        except Exception as exc:
            log.error("LLM classification batch %d failed: %s", i // 10, exc)
            # Mark batch rows as failed — caller handles llm_failed flag
            for j, row in enumerate(batch):
                key = row.txn_id or f"idx-{i+j}"
                results[key] = "__FAILED__"

    return results


def generate_narrative_summary(
    rows: list[CleanedRow],
    anomaly_count: int,
    anomaly_reasons: list[tuple[CleanedRow, str | None]],
) -> dict:
    """
    Single LLM call for narrative + computed stats.
    Returns a dict ready to construct JobSummary.
    """
    _, model = _get_models()

    total_inr = sum(r.amount for r in rows if r.currency == "INR")
    total_usd = sum(r.amount for r in rows if r.currency == "USD")

    merchant_totals: dict[str, Decimal] = defaultdict(Decimal)
    for r in rows:
        merchant_totals[r.merchant] += r.amount
    top_merchants = sorted(
        [{"merchant": m, "total": float(t)} for m, t in merchant_totals.items()],
        key=lambda x: x["total"],
        reverse=True,
    )[:5]

    summary_data = {
        "total_transactions": len(rows),
        "total_spend_inr": float(total_inr),
        "total_spend_usd": float(total_usd),
        "anomaly_count": anomaly_count,
        "top_merchants": top_merchants,
        "sample_merchants": list({r.merchant for r in rows})[:15],
    }

    prompt = (
        "You are a financial analyst. Given this transaction summary data, produce a JSON object. "
        "Respond ONLY with valid JSON, no markdown fences, no explanation.\n\n"
        f"Data:\n{json.dumps(summary_data, indent=2)}\n\n"
        "Return exactly this structure:\n"
        '{"total_spend_inr": 0.0, "total_spend_usd": 0.0, '
        '"top_merchants": [{"merchant": "...", "total": 0.0}], '
        '"anomaly_count": 0, "narrative": "2-3 sentence spending summary", '
        '"risk_level": "low | medium | high"}'
    )

    try:
        raw = _call_with_retry(model, prompt)
        parsed = _safe_parse_json(raw)
        if not isinstance(parsed, dict):
            raise ValueError("Expected JSON object")
        # Sanitise risk_level
        if parsed.get("risk_level") not in ("low", "medium", "high"):
            parsed["risk_level"] = "medium"
        return parsed
    except Exception as exc:
        log.error("Narrative LLM call failed: %s. Using fallback summary.", exc)
        return {
            "total_spend_inr": float(total_inr),
            "total_spend_usd": float(total_usd),
            "top_merchants": top_merchants,
            "anomaly_count": anomaly_count,
            "narrative": "LLM summary unavailable.",
            "risk_level": "medium" if anomaly_count > 0 else "low",
        }
