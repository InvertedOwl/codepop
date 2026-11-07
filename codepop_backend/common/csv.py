"""CSV imports: reading an upload and validating it line by line (Platform, Dev A).

Used by ImportSupplyUsageCSV (forecasting, Dev D) and ImportMaintenanceCSV (maintenance, Dev E):

    csv_import = start_import(caller, CsvImport.SUPPLY_USAGE, upload.name)
    rows, errors = read_csv(upload, SUPPLY_USAGE_HEADER)        # file-level problems raise InvalidInput
    valid, row_errors = validate_rows(rows, SupplyUsageRowSerializer)
    errors += row_errors (+ any cross-row checks, e.g. duplicates)
    if errors:
        return finish_import(csv_import, errors)              # status failed, nothing else saved
    ... write pass with `valid` ...
    finish_import(csv_import, [])                              # status succeeded

Every problem is reported as {"line": int, "field": str, "message": str} (LLD csvImport.errors).
Line 1 is the header; the first data row is line 2. A row check is either a DRF serializer class
("the same serializer the API uses") or a function `check(row, line) -> cleaned` that raises
CsvRowError. Limits from the LLD: at most 10,000 rows and 5 MB.
"""

import csv as _csv
import io
from collections.abc import Callable

from rest_framework import serializers

from common.errors import InvalidInput
from common.models import CsvImport

MAX_ROWS = 10_000
MAX_BYTES = 5 * 1024 * 1024


class CsvRowError(Exception):
    """Raise from a row check: one problem with one field of one row."""

    def __init__(self, field: str, message: str):
        super().__init__(message)
        self.field = field
        self.message = message


def error(line: int, field: str, message: str) -> dict:
    return {"line": line, "field": field, "message": message}


def _text_of(upload) -> tuple[str, str | None]:
    """Return (text, file name) for an UploadedFile, bytes, or str."""
    if upload is None:
        raise InvalidInput("Choose a CSV file to upload.", code="no_file")
    name = getattr(upload, "name", None)
    if name and not name.lower().endswith(".csv"):
        raise InvalidInput("That file isn't a CSV file.", code="not_csv")
    size = getattr(upload, "size", None)
    if size is not None and size > MAX_BYTES:
        raise InvalidInput("The file is larger than 5 MB.", code="file_too_large")
    if hasattr(upload, "read"):
        upload.seek(0)
        data = upload.read(MAX_BYTES + 1)
    else:
        data = upload
    if len(data) > MAX_BYTES:
        raise InvalidInput("The file is larger than 5 MB.", code="file_too_large")
    if isinstance(data, bytes):
        try:
            data = data.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise InvalidInput("That file isn't a CSV file.", code="not_csv") from exc
    elif data.startswith("﻿"):
        data = data[1:]
    if "\x00" in data:
        raise InvalidInput("That file isn't a CSV file.", code="not_csv")
    return data, name


def read_csv(upload, expected_header: list[str]) -> tuple[list[tuple[int, dict]], list[dict]]:
    """Parse an upload whose first line must be exactly `expected_header`.

    Returns (rows, errors): rows are (line number, {column: text}) for every well-formed row;
    errors lists rows with the wrong number of values. Raises InvalidInput for a missing file,
    a file that isn't CSV, a file over the limits, or a missing or wrong header.
    """
    text, _ = _text_of(upload)
    reader = _csv.reader(io.StringIO(text, newline=""))
    try:
        header = next(reader, None)
        expected = ",".join(expected_header)
        if header is None or [h.strip() for h in header] != list(expected_header):
            raise InvalidInput(f"The first line must be: {expected}", code="header_wrong")
        rows, errors = [], []
        for values in reader:
            line = reader.line_num
            if not any(v.strip() for v in values):
                continue  # blank line
            if len(rows) + len(errors) >= MAX_ROWS:
                raise InvalidInput(f"The file has more than {MAX_ROWS:,} rows.", code="too_many_rows")
            if len(values) != len(expected_header):
                errors.append(error(line, "", f"Expected {len(expected_header)} values, found {len(values)}."))
                continue
            rows.append((line, {col: value.strip() for col, value in zip(expected_header, values, strict=True)}))
    except _csv.Error as exc:
        raise InvalidInput("That file isn't a valid CSV file.", code="not_csv") from exc
    return rows, errors


def _serializer_errors(line: int, detail) -> list[dict]:
    found = []
    for field, messages in detail.items():
        name = "" if field == "non_field_errors" else field
        for message in messages if isinstance(messages, list) else [messages]:
            found.append(error(line, name, str(message)))
    return found


def validate_rows(
    rows: list[tuple[int, dict]], check: type[serializers.Serializer] | Callable[[dict, int], dict], *, context=None
) -> tuple[list[tuple[int, dict]], list[dict]]:
    """Check every row (nothing is written). Returns (valid rows as (line, cleaned), errors)."""
    is_serializer = isinstance(check, type) and issubclass(check, serializers.BaseSerializer)
    valid, errors = [], []
    for line, row in rows:
        if is_serializer:
            serializer = check(data=row, context=context or {})
            if serializer.is_valid():
                valid.append((line, serializer.validated_data))
            else:
                errors.extend(_serializer_errors(line, serializer.errors))
            continue
        try:
            valid.append((line, check(row, line)))
        except CsvRowError as exc:
            errors.append(error(line, exc.field, exc.message))
    return valid, errors


def start_import(caller, import_type: str, file_name: str) -> CsvImport:
    """Create the CSVImport row with status `validating` (LLD Import*CSV step 1)."""
    csv_import = CsvImport(uploaded_by=caller, import_type=import_type, file_name=(file_name or "upload.csv")[:255])
    csv_import.save()
    return csv_import


def finish_import(csv_import: CsvImport, errors: list[dict]) -> CsvImport:
    """Mark the import `failed` with its errors (sorted by line), or `succeeded` when there are none."""
    if errors:
        csv_import.status = CsvImport.FAILED
        csv_import.errors = sorted(errors, key=lambda e: (e["line"], e["field"]))
    else:
        csv_import.status = CsvImport.SUCCEEDED
        csv_import.errors = None
    csv_import.save(update_fields=["status", "errors"])
    return csv_import
