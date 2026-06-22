import io
import csv
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation

DATE_FORMATS = ["%d-%m-%Y", "%Y/%m/%d", "%Y-%m-%d", "%d/%m/%Y"]


@dataclass
class CleanedRow:
    txn_id: str | None
    date: date
    merchant: str
    amount: Decimal
    currency: str
    status: str
    category: str
    account_id: str
    notes: str = ""


@dataclass
class CleaningResult:
    rows: list[CleanedRow] = field(default_factory=list)
    raw_count: int = 0
    clean_count: int = 0
    dropped_count: int = 0


def _parse_date(value: str) -> date | None:
    from datetime import datetime
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(value.strip(), fmt).date()
        except ValueError:
            continue
    return None


def _parse_amount(value: str) -> Decimal | None:
    cleaned = value.strip().lstrip("$").replace(",", "")
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        return None


def clean_transactions(csv_text: str) -> CleaningResult:
    reader = csv.DictReader(io.StringIO(csv_text))
    result = CleaningResult()
    seen: set[tuple] = set()

    for raw in reader:
        result.raw_count += 1
        row = {k.strip().lower(): (v or "").strip() for k, v in raw.items()}

        txn_id = row.get("txn_id") or None
        amount_str = row.get("amount", "")
        amount = _parse_amount(amount_str) if amount_str else None

        # Drop rows unrecoverable without both txn_id and amount
        if txn_id is None and amount is None:
            result.dropped_count += 1
            continue

        date_val = _parse_date(row.get("date", ""))
        if date_val is None:
            result.dropped_count += 1
            continue

        if amount is None:
            result.dropped_count += 1
            continue

        merchant = row.get("merchant", "").strip()
        if not merchant:
            result.dropped_count += 1
            continue

        currency = row.get("currency", "").strip().upper()
        status = row.get("status", "").strip().upper()
        category = row.get("category", "").strip() or "Uncategorised"
        account_id = row.get("account_id", "").strip()
        notes = row.get("notes", "").strip()

        # Dedup fingerprint on all meaningful fields
        fingerprint = (txn_id, date_val, merchant, amount, currency, status, account_id)
        if fingerprint in seen:
            result.dropped_count += 1
            continue
        seen.add(fingerprint)

        result.rows.append(
            CleanedRow(
                txn_id=txn_id,
                date=date_val,
                merchant=merchant,
                amount=amount,
                currency=currency,
                status=status,
                category=category,
                account_id=account_id,
                notes=notes,
            )
        )

    result.clean_count = len(result.rows)
    return result
