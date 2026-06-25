from pathlib import Path

from openpyxl import Workbook, load_workbook

from resume_bot.cli import main
from resume_bot.models import DraftEmail


class FakeSearchProvider:
    def search(self, query: str, max_results: int = 5):
        return []


class FakeDraftClient:
    def generate_draft(self, contact, research, resume_text):
        return DraftEmail(subject="Hello Ada", body="Short tailored note")


class FakeGmailSender:
    def __init__(self) -> None:
        self.sent = []

    def send_draft(self, to_email, draft, resume_pdf_path):
        self.sent.append((to_email, draft.subject, str(resume_pdf_path)))
        return "gmail-1"


def write_test_workbook(path: Path) -> None:
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(
        [
            "first_name",
            "last_name",
            "industry",
            "company",
            "linkedin",
            "company_linkedin",
            "company_website",
            "country",
            "work_email",
            "phone_number",
            "location",
            "job_title",
            "expertise",
            "languages",
            "profile_summary",
            "company_domain",
            "company_country",
            "company_location",
            "job_title_current_company",
            "company_description",
        ]
    )
    sheet.append(
        [
            "Ada",
            "Lovelace",
            "Technology",
            "Analytical Engines",
            "https://linkedin.com/in/ada",
            "https://linkedin.com/company/analytical-engines",
            "https://analytical.example.com",
            "Australia",
            "ada@example.com",
            "",
            "Melbourne",
            "Recruiter",
            "",
            "",
            "Tech recruiter",
            "analytical.example.com",
            "Australia",
            "Melbourne",
            "Recruiter",
            "Consulting and analytics company",
        ]
    )
    workbook.save(path)


def test_cli_run_dry_run_marks_contact_approved(tmp_path: Path, monkeypatch) -> None:
    workbook_path = tmp_path / "contacts.xlsx"
    write_test_workbook(workbook_path)
    resume_path = tmp_path / "resume.pdf"
    resume_path.write_bytes(b"%PDF-1.4 test")
    db_path = tmp_path / "bot.sqlite3"

    outputs: list[str] = []
    rc = main(
        [
            "--workbook-path",
            str(workbook_path),
            "--resume-path",
            str(resume_path),
            "--db-path",
            str(db_path),
            "run",
            "--limit",
            "1",
        ],
        input_func=lambda prompt: "s",
        output_func=outputs.append,
        search_provider=FakeSearchProvider(),
        draft_client=FakeDraftClient(),
        gmail_sender=FakeGmailSender(),
        resume_text_override="Resume text",
    )
    assert rc == 0
    assert any("Draft approved and saved" in line for line in outputs)

    outputs = []
    rc = main(
        [
            "--workbook-path",
            str(workbook_path),
            "--resume-path",
            str(resume_path),
            "--db-path",
            str(db_path),
            "status",
        ],
        output_func=outputs.append,
    )
    assert rc == 0
    assert any("approved" in line for line in outputs)


def test_cli_send_can_override_recipient_and_updates_workbook(tmp_path: Path) -> None:
    workbook_path = tmp_path / "contacts.xlsx"
    write_test_workbook(workbook_path)
    resume_path = tmp_path / "resume.pdf"
    resume_path.write_bytes(b"%PDF-1.4 test")
    db_path = tmp_path / "bot.sqlite3"
    gmail_sender = FakeGmailSender()

    rc = main(
        [
            "--workbook-path",
            str(workbook_path),
            "--resume-path",
            str(resume_path),
            "--db-path",
            str(db_path),
            "run",
            "--limit",
            "1",
            "--send",
            "--test-to",
            "arnav.gonge@gmail.com",
        ],
        input_func=lambda prompt: "s",
        output_func=lambda message: None,
        search_provider=FakeSearchProvider(),
        draft_client=FakeDraftClient(),
        gmail_sender=gmail_sender,
        resume_text_override="Resume text",
    )

    assert rc == 0
    assert gmail_sender.sent == [
        ("arnav.gonge@gmail.com", "Hello Ada", str(resume_path.resolve()))
    ]

    workbook = load_workbook(workbook_path)
    sheet = workbook[workbook.sheetnames[0]]
    headers = [cell.value for cell in sheet[1]]
    status_col = headers.index("resume_bot_status") + 1
    sent_to_col = headers.index("resume_bot_sent_to") + 1
    assert sheet.cell(row=2, column=status_col).value == "test_sent"
    assert sheet.cell(row=2, column=sent_to_col).value == "arnav.gonge@gmail.com"


def test_cli_start_continues_from_next_recruiter(tmp_path: Path) -> None:
    workbook_path = tmp_path / "contacts.xlsx"
    write_test_workbook(workbook_path)
    resume_path = tmp_path / "resume.pdf"
    resume_path.write_bytes(b"%PDF-1.4 test")
    db_path = tmp_path / "bot.sqlite3"

    answers = iter(["1", "1", "1", "s"])
    outputs: list[str] = []
    rc = main(
        [
            "--workbook-path",
            str(workbook_path),
            "--resume-path",
            str(resume_path),
            "--db-path",
            str(db_path),
            "start",
        ],
        input_func=lambda prompt: next(answers),
        output_func=outputs.append,
        search_provider=FakeSearchProvider(),
        draft_client=FakeDraftClient(),
        gmail_sender=FakeGmailSender(),
        resume_text_override="Resume text",
    )

    assert rc == 0
    assert any("Resume Bot guided start" in line for line in outputs)
    assert any("Draft approved and saved" in line for line in outputs)


def test_cli_start_can_find_recruiter_by_name(tmp_path: Path) -> None:
    workbook_path = tmp_path / "contacts.xlsx"
    write_test_workbook(workbook_path)
    resume_path = tmp_path / "resume.pdf"
    resume_path.write_bytes(b"%PDF-1.4 test")
    db_path = tmp_path / "bot.sqlite3"

    answers = iter(["3", "Ada", "1", "1", "s"])
    outputs: list[str] = []
    rc = main(
        [
            "--workbook-path",
            str(workbook_path),
            "--resume-path",
            str(resume_path),
            "--db-path",
            str(db_path),
            "start",
        ],
        input_func=lambda prompt: next(answers),
        output_func=outputs.append,
        search_provider=FakeSearchProvider(),
        draft_client=FakeDraftClient(),
        gmail_sender=FakeGmailSender(),
        resume_text_override="Resume text",
    )

    assert rc == 0
    assert any("1. Row 2: Ada Lovelace" in line for line in outputs)
    assert any("Recruiter: Ada Lovelace" in line for line in outputs)


def test_cli_start_can_test_send_to_prompted_email(tmp_path: Path) -> None:
    workbook_path = tmp_path / "contacts.xlsx"
    write_test_workbook(workbook_path)
    resume_path = tmp_path / "resume.pdf"
    resume_path.write_bytes(b"%PDF-1.4 test")
    db_path = tmp_path / "bot.sqlite3"
    gmail_sender = FakeGmailSender()

    answers = iter(["1", "2", "friend@example.com", "1", "s"])
    rc = main(
        [
            "--workbook-path",
            str(workbook_path),
            "--resume-path",
            str(resume_path),
            "--db-path",
            str(db_path),
            "start",
        ],
        input_func=lambda prompt: next(answers),
        output_func=lambda message: None,
        search_provider=FakeSearchProvider(),
        draft_client=FakeDraftClient(),
        gmail_sender=gmail_sender,
        resume_text_override="Resume text",
    )

    assert rc == 0
    assert gmail_sender.sent == [
        ("friend@example.com", "Hello Ada", str(resume_path.resolve()))
    ]
