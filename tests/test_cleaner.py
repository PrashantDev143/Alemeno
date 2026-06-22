from decimal import Decimal
from app.services.cleaner import clean_transactions


CLEAN_CSV = """txn_id,date,merchant,amount,currency,status,category,account_id,notes
TXN001,15-01-2024,Swiggy,$120.50,INR,completed,Food,ACC001,
TXN002,2024/01/16,Amazon,$4500.00,INR,completed,Shopping,ACC001,
TXN003,17-01-2024,Ola,$85.00,INR,completed,,ACC002,
"""

DUPE_CSV = """txn_id,date,merchant,amount,currency,status,category,account_id,notes
TXN001,15-01-2024,Swiggy,$120.50,INR,completed,Food,ACC001,
TXN001,15-01-2024,Swiggy,$120.50,INR,completed,Food,ACC001,
"""

BAD_ROW_CSV = """txn_id,date,merchant,amount,currency,status,category,account_id,notes
,16-01-2024,,,,,,,
TXN002,17-01-2024,Amazon,$100.00,INR,completed,Shopping,ACC001,
"""

DATE_FORMAT_CSV = """txn_id,date,merchant,amount,currency,status,category,account_id,notes
TXN001,15-01-2024,Swiggy,$100.00,INR,completed,Food,ACC001,
TXN002,2024/01/16,Amazon,$200.00,INR,completed,Shopping,ACC001,
TXN003,2024-01-17,Ola,$50.00,INR,completed,Transport,ACC001,
"""


def test_clean_parses_all_date_formats():
    result = clean_transactions(DATE_FORMAT_CSV)
    assert result.clean_count == 3


def test_clean_strips_dollar_sign():
    result = clean_transactions(CLEAN_CSV)
    amounts = {r.txn_id: r.amount for r in result.rows}
    assert amounts["TXN001"] == Decimal("120.50")
    assert amounts["TXN002"] == Decimal("4500.00")


def test_clean_fills_missing_category():
    result = clean_transactions(CLEAN_CSV)
    txn3 = next(r for r in result.rows if r.txn_id == "TXN003")
    assert txn3.category == "Uncategorised"


def test_clean_uppercases_currency_and_status():
    result = clean_transactions(CLEAN_CSV)
    for row in result.rows:
        assert row.currency == row.currency.upper()
        assert row.status == row.status.upper()


def test_clean_drops_duplicates():
    result = clean_transactions(DUPE_CSV)
    assert result.raw_count == 2
    assert result.clean_count == 1
    assert result.dropped_count == 1


def test_clean_drops_unrecoverable_rows():
    result = clean_transactions(BAD_ROW_CSV)
    assert result.raw_count == 2
    assert result.clean_count == 1
    assert result.dropped_count == 1


def test_anomaly_statistical_outlier():
    from app.services.anomaly import detect_anomalies
    from app.services.cleaner import CleanedRow
    from datetime import date

    rows = [
        CleanedRow("T1", date(2024, 1, 1), "A", Decimal("100"), "INR", "COMPLETED", "Food", "ACC1"),
        CleanedRow("T2", date(2024, 1, 2), "B", Decimal("120"), "INR", "COMPLETED", "Food", "ACC1"),
        CleanedRow("T3", date(2024, 1, 3), "C", Decimal("90"), "INR", "COMPLETED", "Food", "ACC1"),
        CleanedRow("T4", date(2024, 1, 4), "D", Decimal("50000"), "INR", "COMPLETED", "Food", "ACC1"),
    ]
    results = detect_anomalies(rows)
    flagged = [r for r, reason in results if reason is not None]
    assert any(r.txn_id == "T4" for r in flagged)


def test_anomaly_currency_mismatch():
    from app.services.anomaly import detect_anomalies
    from app.services.cleaner import CleanedRow
    from datetime import date

    rows = [
        CleanedRow("T1", date(2024, 1, 1), "Swiggy", Decimal("100"), "USD", "COMPLETED", "Food", "ACC1"),
    ]
    results = detect_anomalies(rows)
    reason = results[0][1]
    assert reason is not None
    assert "USD" in reason


def test_anomaly_suspicious_notes():
    from app.services.anomaly import detect_anomalies
    from app.services.cleaner import CleanedRow
    from datetime import date

    rows = [
        CleanedRow("T1", date(2024, 1, 1), "Shop", Decimal("500"), "INR", "COMPLETED", "Food", "ACC1", notes="SUSPICIOUS"),
    ]
    results = detect_anomalies(rows)
    reason = results[0][1]
    assert reason is not None
    assert "SUSPICIOUS" in reason
