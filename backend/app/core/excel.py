"""Spreadsheet helpers: export rows to .xlsx, and read uploaded .xlsx or .csv tables."""

import csv
import io
from collections.abc import Iterable, Sequence
from decimal import Decimal
from enum import Enum
from typing import Any

from fastapi import UploadFile
from fastapi.responses import Response
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font

from app.core.config import settings
from app.core.exceptions import RuleViolation

XLSX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _cell(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, Enum):
        return value.value
    return value


def xlsx_bytes(
    headers: Sequence[str], rows: Iterable[Sequence[Any]], sheet: str = "Sheet1"
) -> bytes:
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = sheet[:31]
    worksheet.append(list(headers))
    for cell in worksheet[1]:
        cell.font = Font(bold=True)
    for row in rows:
        worksheet.append([_cell(v) for v in row])
    for column in worksheet.columns:
        width = max((len(str(c.value)) for c in column if c.value is not None), default=8)
        worksheet.column_dimensions[column[0].column_letter].width = min(max(width + 2, 10), 60)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def xlsx_response(filename: str, headers: Sequence[str], rows: Iterable[Sequence[Any]]) -> Response:
    """A downloadable .xlsx file. `filename` without extension."""
    return Response(
        content=xlsx_bytes(headers, rows),
        media_type=XLSX_MEDIA_TYPE,
        headers={"Content-Disposition": f'attachment; filename="{filename}.xlsx"'},
    )


def read_table(upload: UploadFile, max_rows: int = 2000) -> list[dict[str, str]]:
    """Read the first sheet of an .xlsx file, or a .csv file, into dicts keyed by the header row.

    Header names are stripped; cell values become trimmed strings ("" for empty cells).
    """
    name = (upload.filename or "").lower()
    data = upload.file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise RuleViolation(f"Files must be {settings.max_upload_mb} MB or smaller")

    if name.endswith(".csv"):
        text = data.decode("utf-8-sig", errors="replace")
        raw_rows = list(csv.reader(io.StringIO(text)))
    elif name.endswith(".xlsx"):
        try:
            workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        except Exception:  # openpyxl raises several types for bad files
            raise RuleViolation("This is not a readable .xlsx file") from None
        raw_rows = [list(r) for r in workbook.active.iter_rows(values_only=True)]
    else:
        raise RuleViolation("Upload a .xlsx or .csv file")

    raw_rows = [r for r in raw_rows if any(v not in (None, "") for v in r)]
    if not raw_rows:
        raise RuleViolation("The file is empty")
    if len(raw_rows) - 1 > max_rows:
        raise RuleViolation(f"Upload at most {max_rows} rows at a time")

    headers = [str(h).strip() if h is not None else "" for h in raw_rows[0]]
    table = []
    for raw in raw_rows[1:]:
        values = [("" if v is None else str(v).strip()) for v in raw]
        values += [""] * (len(headers) - len(values))
        table.append({h: values[i] for i, h in enumerate(headers) if h})
    return table
