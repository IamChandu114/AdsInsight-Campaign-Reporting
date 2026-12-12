import csv, io
from pydantic import ValidationError
from app.schemas import DailyRow

REQUIRED = ["customer_id", "campaign_id", "date", "impressions", "clicks", "cost", "conversions"]

def parse_csv(text: str) -> tuple[list[DailyRow], list[dict]]:
    """Returns (valid rows, errors). Never raises on bad rows: the caller reports them back to the client."""
    reader = csv.DictReader(io.StringIO(text))
    missing = [c for c in REQUIRED if c not in (reader.fieldnames or [])]
    if missing:
        raise ValueError(f"missing required columns: {missing}")
    rows, errors = [], []
    for i, rec in enumerate(reader, start=2):  # line 1 is the header
        try:
            rec = {k: (v.strip() if isinstance(v, str) else v) for k, v in rec.items() if k is not None}
            if rec.get("conversion_value", "") == "":
                rec.pop("conversion_value", None)
            rows.append(DailyRow(**rec))
        except (ValidationError, TypeError) as e:
            errors.append({"line": i, "error": str(e).splitlines()[0] if isinstance(e, TypeError) else e.errors()[0]["msg"]})
    return rows, errors
