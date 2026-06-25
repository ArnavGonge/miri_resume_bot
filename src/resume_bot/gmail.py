from __future__ import annotations

import base64
from email.message import EmailMessage
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

from resume_bot.models import DraftEmail

SCOPES = ["https://www.googleapis.com/auth/gmail.send"]


def create_raw_message(
    draft: DraftEmail,
    to_email: str,
    resume_pdf_path: str | Path,
    from_email: str = "",
) -> str:
    message = EmailMessage()
    message["To"] = to_email
    message["Subject"] = draft.subject
    if from_email:
        message["From"] = from_email
    message.set_content(draft.body)

    attachment_path = Path(resume_pdf_path)
    message.add_attachment(
        attachment_path.read_bytes(),
        maintype="application",
        subtype="pdf",
        filename=attachment_path.name,
    )
    raw_bytes = base64.urlsafe_b64encode(message.as_bytes())
    return raw_bytes.decode("utf-8")


class GmailSender:
    def __init__(
        self,
        credentials_path: str | Path,
        token_path: str | Path,
        from_email: str = "",
    ) -> None:
        self.credentials_path = Path(credentials_path)
        self.token_path = Path(token_path)
        self.from_email = from_email

    def build_service(self):
        creds = None
        if self.token_path.exists():
            creds = Credentials.from_authorized_user_file(str(self.token_path), SCOPES)
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        if not creds or not creds.valid:
            flow = InstalledAppFlow.from_client_secrets_file(str(self.credentials_path), SCOPES)
            creds = flow.run_local_server(port=0)
            self.token_path.parent.mkdir(parents=True, exist_ok=True)
            self.token_path.write_text(creds.to_json(), encoding="utf-8")
        return build("gmail", "v1", credentials=creds)

    def send_draft(self, to_email: str, draft: DraftEmail, resume_pdf_path: str | Path) -> str:
        service = self.build_service()
        raw = create_raw_message(
            draft=draft,
            to_email=to_email,
            resume_pdf_path=resume_pdf_path,
            from_email=self.from_email,
        )
        response = (
            service.users()
            .messages()
            .send(userId="me", body={"raw": raw})
            .execute()
        )
        return str(response.get("id", ""))
