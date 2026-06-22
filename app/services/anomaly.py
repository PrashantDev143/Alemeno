from collections import defaultdict
from decimal import Decimal
from statistics import median

from app.services.cleaner import CleanedRow

# Merchants that should only transact in INR
INDIAN_MERCHANTS = {"Swiggy", "Ola", "IRCTC", "Zomato", "Rapido", "BigBasket"}
SUSPICIOUS_NOTES = {"SUSPICIOUS", "Duplicate?"}


def _median_by_account(rows: list[CleanedRow]) -> dict[str, Decimal]:
    buckets: dict[str, list[float]] = defaultdict(list)
    for row in rows:
        buckets[row.account_id].append(float(row.amount))
    return {acct: Decimal(str(median(amounts))) for acct, amounts in buckets.items()}


def detect_anomalies(rows: list[CleanedRow]) -> list[tuple[CleanedRow, str | None]]:
    """
    Returns list of (row, anomaly_reason | None).
    anomaly_reason is None when the row is clean.
    """
    account_medians = _median_by_account(rows)
    results: list[tuple[CleanedRow, str | None]] = []

    for row in rows:
        reasons: list[str] = []

        med = account_medians.get(row.account_id)
        if med and med > 0 and row.amount > 3 * med:
            reasons.append(f"Amount {row.amount} exceeds 3× account median ({med})")

        if row.currency == "USD" and row.merchant in INDIAN_MERCHANTS:
            reasons.append(f"Currency USD used with Indian merchant '{row.merchant}'")

        for keyword in SUSPICIOUS_NOTES:
            if keyword in row.notes:
                reasons.append(f"Notes contain '{keyword}'")
                break

        anomaly_reason = " | ".join(reasons) if reasons else None
        results.append((row, anomaly_reason))

    return results
