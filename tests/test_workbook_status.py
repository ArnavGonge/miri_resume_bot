import sqlite3
from pathlib import Path

from openpyxl import Workbook, load_workbook

from resume_bot.workbook_status import sync_record_to_workbook


def test_sync_record_to_workbook_colors_sent_row(tmp_path: Path) -> None:
    workbook_path = tmp_path / "contacts.xlsx"
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["first_name", "last_name", "company", "work_email"])
    sheet.append(["Ada", "Lovelace", "Analytical Engines", "ada@example.com"])
    workbook.save(workbook_path)

    db_path = tmp_path / "records.sqlite3"
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    connection.execute(
        """
        CREATE TABLE records (
            row_number INTEGER,
            status TEXT,
            updated_at TEXT,
            sent_to TEXT,
            gmail_message_id TEXT,
            latest_subject TEXT,
            error_message TEXT
        )
        """
    )
    connection.execute(
        """
        INSERT INTO records VALUES (
            2,
            'sent',
            '2026-06-25 10:00:00',
            'ada@example.com',
            'gmail-1',
            'Hello Ada',
            ''
        )
        """
    )
    record = connection.execute("SELECT * FROM records").fetchone()

    sync_record_to_workbook(workbook_path, record)

    saved = load_workbook(workbook_path)
    saved_sheet = saved[saved.sheetnames[0]]
    headers = [cell.value for cell in saved_sheet[1]]
    status_col = headers.index("resume_bot_status") + 1

    assert headers[:5] == [
        "sent_or_not",
        "first_name",
        "last_name",
        "company",
        "work_email",
    ]
    assert saved_sheet.cell(row=2, column=1).value == "sent"
    assert saved_sheet.cell(row=2, column=status_col).value == "sent"
    assert saved_sheet.cell(row=2, column=1).fill.fgColor.rgb == "FFC6EFCE"
    assert saved_sheet.cell(row=2, column=status_col).fill.fgColor.rgb == "FFC6EFCE"


def test_sync_record_to_workbook_marks_non_sent_status_as_not_sent(tmp_path: Path) -> None:
    workbook_path = tmp_path / "contacts.xlsx"
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["sent_or_not", "first_name", "last_name", "company", "work_email"])
    sheet.append(["not sent", "Ada", "Lovelace", "Analytical Engines", "ada@example.com"])
    workbook.save(workbook_path)

    db_path = tmp_path / "records.sqlite3"
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    connection.execute(
        """
        CREATE TABLE records (
            row_number INTEGER,
            status TEXT,
            updated_at TEXT,
            sent_to TEXT,
            gmail_message_id TEXT,
            latest_subject TEXT,
            error_message TEXT
        )
        """
    )
    connection.execute(
        """
        INSERT INTO records VALUES (
            2,
            'approved',
            '2026-06-25 10:00:00',
            '',
            '',
            'Hello Ada',
            ''
        )
        """
    )
    record = connection.execute("SELECT * FROM records").fetchone()

    sync_record_to_workbook(workbook_path, record)

    saved = load_workbook(workbook_path)
    saved_sheet = saved[saved.sheetnames[0]]
    assert saved_sheet.cell(row=2, column=1).value == "not sent"
