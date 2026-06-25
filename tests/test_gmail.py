import base64
from email import policy
from email.parser import BytesParser
from pathlib import Path

from resume_bot.gmail import create_raw_message
from resume_bot.models import DraftEmail


def test_create_raw_message_attaches_pdf(tmp_path: Path) -> None:
    pdf_path = tmp_path / "resume.pdf"
    pdf_path.write_bytes(b"%PDF-1.4")
    raw = create_raw_message(
        draft=DraftEmail(subject="Hello", body="Message body"),
        to_email="recruiter@example.com",
        resume_pdf_path=pdf_path,
        from_email="me@example.com",
    )
    decoded = base64.urlsafe_b64decode(raw.encode("utf-8"))
    message = BytesParser(policy=policy.default).parsebytes(decoded)
    assert message["Subject"] == "Hello"
    attachments = list(message.iter_attachments())
    assert len(attachments) == 1
    assert attachments[0].get_filename() == "resume.pdf"
