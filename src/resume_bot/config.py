from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def load_dotenv(path: str | Path = ".env") -> None:
    env_path = Path(path)
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


@dataclass(slots=True)
class BotConfig:
    workbook_path: Path
    resume_pdf_path: Path
    database_path: Path
    gmail_credentials_path: Path
    gmail_token_path: Path
    gemini_api_key: str
    gemini_model: str
    from_email: str = ""

    @classmethod
    def from_env(cls, project_root: str | Path = ".") -> BotConfig:
        load_dotenv()
        root = Path(project_root).resolve()
        return cls(
            workbook_path=root / "data" / "Recruiters_Consultants_VICandNSW.xlsx",
            resume_pdf_path=root / "data" / "Mridini_Sehgal_CV_General_Preview.pdf",
            database_path=root / "data" / "resume_bot.sqlite3",
            gmail_credentials_path=root
            / os.environ.get("GMAIL_CREDENTIALS_PATH", "credentials/gmail_client_secret.json"),
            gmail_token_path=root
            / os.environ.get("GMAIL_TOKEN_PATH", "credentials/gmail_token.json"),
            gemini_api_key=os.environ.get("GEMINI_API_KEY", ""),
            gemini_model=os.environ.get("GEMINI_MODEL", "gemini-2.5-flash"),
            from_email=os.environ.get("GMAIL_FROM_EMAIL", ""),
        )
