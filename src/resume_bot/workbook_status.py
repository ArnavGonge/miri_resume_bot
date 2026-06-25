from __future__ import annotations

import sqlite3
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import PatternFill

SENT_STATUS_HEADER = "sent_or_not"
PROGRESS_HEADERS = [
    "resume_bot_status",
    "resume_bot_updated_at",
    "resume_bot_sent_to",
    "resume_bot_gmail_message_id",
    "resume_bot_subject",
    "resume_bot_error",
]

STATUS_FILLS = {
    "sent": "FFC6EFCE",
    "test_sent": "FFD9EAF7",
    "approved": "FFE2F0D9",
    "drafted": "FFFFF2CC",
    "researched": "FFFFF2CC",
    "failed": "FFF4CCCC",
    "skipped": "FFD9D9D9",
    "denied": "FFBFBFBF",
}


def sync_record_to_workbook(workbook_path: str | Path, record: sqlite3.Row) -> None:
    workbook = load_workbook(workbook_path)
    sheet = workbook[workbook.sheetnames[0]]
    header_indexes = _ensure_headers(sheet)
    row_number = int(record["row_number"])
    status = str(record["status"])
    values = {
        SENT_STATUS_HEADER: _sent_or_not(status),
        "resume_bot_status": record["status"],
        "resume_bot_updated_at": record["updated_at"],
        "resume_bot_sent_to": record["sent_to"],
        "resume_bot_gmail_message_id": record["gmail_message_id"],
        "resume_bot_subject": record["latest_subject"],
        "resume_bot_error": record["error_message"],
    }
    for header, value in values.items():
        sheet.cell(row=row_number, column=header_indexes[header]).value = value
    _apply_row_fill(sheet, row_number, status)
    workbook.save(workbook_path)


def _ensure_headers(sheet) -> dict[str, int]:
    first_header = str(sheet.cell(row=1, column=1).value or "").strip()
    if first_header != SENT_STATUS_HEADER:
        sheet.insert_cols(1)
        sheet.cell(row=1, column=1).value = SENT_STATUS_HEADER
        for row_number in range(2, sheet.max_row + 1):
            sheet.cell(row=row_number, column=1).value = "not sent"

    existing = {
        str(cell.value).strip(): cell.column
        for cell in sheet[1]
        if cell.value is not None and str(cell.value).strip()
    }
    next_column = sheet.max_column + 1
    for header in PROGRESS_HEADERS:
        if header in existing:
            continue
        sheet.cell(row=1, column=next_column).value = header
        existing[header] = next_column
        next_column += 1
    return existing


def _sent_or_not(status: str) -> str:
    return "sent" if status == "sent" else "not sent"


def _apply_row_fill(sheet, row_number: int, status: str) -> None:
    color = STATUS_FILLS.get(status)
    if color is None:
        return
    fill = PatternFill(fill_type="solid", fgColor=color)
    for column in range(1, sheet.max_column + 1):
        sheet.cell(row=row_number, column=column).fill = fill
