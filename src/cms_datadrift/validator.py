"""Basic, read-only inspection for CMS educational CSV files."""
import csv
import hashlib
import math
from pathlib import Path

REQUIRED = ("Run", "Event", "M", "pt1", "pt2")
MEASUREMENTS = ("M", "pt1", "pt2")
IDENTIFIERS = ("Run", "Event")


def inspect_csv(path):
    """Inspect a CSV without changing it; raise ValueError on unreadable structure."""
    path = Path(path)
    if not path.is_file():
        raise ValueError(f"Input file does not exist: {path}")
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    counts = {name: {"missing": 0, "invalid_numeric": 0, "nonfinite": 0, "negative": 0} for name in MEASUREMENTS}
    identifier_counts = {name: {"missing": 0, "invalid_numeric": 0, "nonfinite": 0} for name in IDENTIFIERS}
    seen = set()
    duplicates = 0
    identifier_missing = 0
    count = 0
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as source:
            reader = csv.DictReader(source, strict=True)
            if not reader.fieldnames:
                raise ValueError("CSV is empty or has no header")
            absent = [column for column in REQUIRED if column not in reader.fieldnames]
            if absent:
                raise ValueError("Missing required columns: " + ", ".join(absent))
            if len(reader.fieldnames) != len(set(reader.fieldnames)):
                raise ValueError("CSV header contains repeated column names")
            for row in reader:
                count += 1
                if None in row or any(value is None for value in row.values()):
                    raise ValueError(f"Invalid number of fields at CSV line {reader.line_num}")
                key = (row["Run"].strip(), row["Event"].strip())
                if not all(key):
                    identifier_missing += 1
                elif key in seen:
                    duplicates += 1
                else:
                    seen.add(key)
                for name in MEASUREMENTS:
                    value = row[name].strip()
                    if not value:
                        counts[name]["missing"] += 1
                        continue
                    try:
                        number = float(value)
                    except ValueError:
                        counts[name]["invalid_numeric"] += 1
                        continue
                    if not math.isfinite(number):
                        counts[name]["nonfinite"] += 1
                    elif number < 0:
                        counts[name]["negative"] += 1
                for name in IDENTIFIERS:
                    value = row[name].strip()
                    if not value:
                        identifier_counts[name]["missing"] += 1
                        continue
                    try:
                        number = float(value)
                    except ValueError:
                        identifier_counts[name]["invalid_numeric"] += 1
                        continue
                    if not math.isfinite(number):
                        identifier_counts[name]["nonfinite"] += 1
            if count == 0:
                raise ValueError("CSV contains a header but no data rows")
    except (OSError, UnicodeError, csv.Error) as exc:
        raise ValueError(f"Could not read CSV: {exc}") from exc
    return {"input_path": str(path), "size_bytes": path.stat().st_size, "sha256": digest.hexdigest(),
            "row_count": count, "column_names": reader.fieldnames,
            "missing_identifier_rows": identifier_missing,
            "duplicate_run_event_rows": duplicates, "identifier_columns": identifier_counts, "columns": counts,
            "interpretation": "Repeated Run+Event keys may require domain review; this count alone does not establish a detector fault."}
