from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from openpyxl import load_workbook

from resume_bot.models import Contact


def _normalize_header(value: object) -> str:
    return str(value or "").strip().lower().replace(" ", "_")


def _cell_text(value: object) -> str:
    return str(value or "").strip()


def iter_contacts(workbook_path: str | Path) -> Iterator[Contact]:
    workbook = load_workbook(filename=workbook_path, read_only=True, data_only=True)
    sheet = workbook[workbook.sheetnames[0]]
    rows = sheet.iter_rows(values_only=True)
    headers = [_normalize_header(cell) for cell in next(rows)]
    for row_index, values in enumerate(rows, start=2):
        row = {
            header: _cell_text(value)
            for header, value in zip(headers, values, strict=False)
        }
        email = row.get("work_email", "")
        if not email:
            continue
        yield Contact(
            row_number=row_index,
            first_name=row.get("first_name", ""),
            last_name=row.get("last_name", ""),
            industry=row.get("industry", ""),
            company=row.get("company", ""),
            linkedin=row.get("linkedin", ""),
            company_linkedin=row.get("company_linkedin", ""),
            company_website=row.get("company_website", ""),
            country=row.get("country", ""),
            work_email=email,
            phone_number=row.get("phone_number", ""),
            location=row.get("location", ""),
            job_title=row.get("job_title", ""),
            expertise=row.get("expertise", ""),
            languages=row.get("languages", ""),
            profile_summary=row.get("profile_summary", ""),
            company_domain=row.get("company_domain", ""),
            company_country=row.get("company_country", ""),
            company_location=row.get("company_location", ""),
            job_title_current_company=row.get("job_title_current_company", ""),
            company_description=row.get("company_description", ""),
        )
