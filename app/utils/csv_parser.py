import csv
import io


def validate_and_parse_csv(raw_bytes: bytes, required_columns: set[str]) -> int:
    """
    Decodes, validates headers, and returns the number of data rows.
    Raises ValueError with a human-readable message on any issue.
    """
    try:
        text = raw_bytes.decode("utf-8-sig")  # handle BOM
    except UnicodeDecodeError:
        text = raw_bytes.decode("latin-1")

    reader = csv.DictReader(io.StringIO(text))

    if reader.fieldnames is None:
        raise ValueError("CSV file has no headers.")

    headers = {h.strip().lower() for h in reader.fieldnames if h}
    missing = required_columns - headers
    if missing:
        raise ValueError(f"CSV is missing required columns: {', '.join(sorted(missing))}")

    row_count = sum(1 for _ in reader)
    if row_count == 0:
        raise ValueError("CSV file contains no data rows.")

    return row_count
