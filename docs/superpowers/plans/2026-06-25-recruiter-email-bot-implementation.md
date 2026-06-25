# Recruiter Email Bot Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a `uv`-managed Python CLI that reads the recruiter XLSX and resume PDF, finds relevant roles from LinkedIn/company career pages, drafts Gemini emails, tracks progress in SQLite, and sends Gmail messages only after approval.

**Architecture:** The app is a small Python package with focused modules for contacts, resume extraction, tracking, search/roles, drafting, Gmail sending, and CLI orchestration. External services are wrapped behind small interfaces so tests can run offline and Docker can run the same package anywhere.

**Tech Stack:** Python 3.12, uv, pytest, openpyxl, google-genai, Google Gmail API client libraries, SQLite, DuckDuckGo-compatible free search, pdftotext/poppler, Docker.

---

## References

- Gemini Python SDK setup: Google documents `google-genai`, `GEMINI_API_KEY`, and `client.interactions.create`.
- Gmail sending: Google documents MIME messages encoded as base64URL strings in the Gmail API `raw` field and supports attachments through multipart MIME messages.
- Gmail OAuth quickstart: Google documents Python OAuth with `google-auth-oauthlib` and `google-api-python-client`.

## File Structure

Create:

- `pyproject.toml`: uv project metadata, dependencies, CLI entrypoint, pytest config.
- `.python-version`: Python version pin for uv.
- `.gitignore`: local env, credentials, cache, build artifacts.
- `.env.example`: required environment variables.
- `README.md`: setup, OAuth, dry-run, send, Docker usage.
- `Dockerfile`: uv-based image with `poppler-utils`.
- `.dockerignore`: keep credentials/cache/build output out of Docker context.
- `src/resume_bot/__init__.py`: package marker and version.
- `src/resume_bot/__main__.py`: `python -m resume_bot` entry.
- `src/resume_bot/models.py`: dataclasses and status constants.
- `src/resume_bot/config.py`: CLI/env/default config.
- `src/resume_bot/contacts.py`: XLSX parsing.
- `src/resume_bot/resume.py`: `pdftotext` extraction.
- `src/resume_bot/cache.py`: SQLite schema and ledger.
- `src/resume_bot/roles.py`: query generation, filtering, ranking.
- `src/resume_bot/search.py`: free search adapter plus test fake support.
- `src/resume_bot/gemini.py`: prompt construction and draft generation.
- `src/resume_bot/gmail.py`: OAuth, MIME attachment creation, Gmail send.
- `src/resume_bot/cli.py`: command routing and approval flow.
- `tests/test_contacts.py`: workbook parsing tests.
- `tests/test_resume.py`: resume extraction tests with mocked subprocess.
- `tests/test_cache.py`: status ledger tests.
- `tests/test_roles.py`: role matching tests.
- `tests/test_gemini.py`: prompt and fake draft tests.
- `tests/test_gmail.py`: MIME attachment tests.
- `tests/test_cli.py`: dry-run and approval-flow tests.

Modify:

- `docs/superpowers/specs/2026-06-25-recruiter-email-bot-design.md`: append a short implementation note that the project is uv-managed and Docker-ready.

Do not modify:

- `data/Recruiters_Consultants_VICandNSW.xlsx`
- `data/Mridini_Sehgal_CV_General_Preview.pdf`

## Task 1: Initialize uv Project And Docker Skeleton

**Files:**
- Create: `pyproject.toml`
- Create: `.python-version`
- Create: `.gitignore`
- Create: `.env.example`
- Create: `.dockerignore`
- Create: `Dockerfile`
- Create: `README.md`
- Create: `src/resume_bot/__init__.py`
- Create: `src/resume_bot/__main__.py`
- Create: `src/resume_bot/cli.py`

- [ ] **Step 1: Initialize the uv package**

Run:

```bash
uv init --package --python 3.12 --name resume-bot .
```

Expected: uv creates a package layout with `pyproject.toml`, `.python-version`, and `src/resume_bot`.

If uv refuses because files already exist, create the files in the following steps manually and continue.

- [ ] **Step 2: Replace `pyproject.toml` with the project configuration**

Write:

```toml
[project]
name = "resume-bot"
version = "0.1.0"
description = "CLI bot for recruiter outreach drafts and Gmail approval-based sending"
readme = "README.md"
requires-python = ">=3.12"
dependencies = [
  "ddgs>=9.0.0",
  "google-api-python-client>=2.170.0",
  "google-auth-httplib2>=0.2.0",
  "google-auth-oauthlib>=1.2.0",
  "google-genai>=1.20.0",
  "openpyxl>=3.1.0",
]

[project.scripts]
resume-bot = "resume_bot.cli:main"

[dependency-groups]
dev = [
  "pytest>=8.0.0",
  "ruff>=0.11.0",
]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["src"]

[tool.ruff]
line-length = 100
target-version = "py312"

[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B"]
```

- [ ] **Step 3: Add runtime metadata and ignore files**

Write `.python-version`:

```text
3.12
```

Write `.gitignore`:

```gitignore
.env
.venv/
__pycache__/
*.py[cod]
.pytest_cache/
.ruff_cache/
dist/
build/
*.egg-info/
credentials/
data/*.sqlite3
data/*.sqlite3-*
outputs/
```

Write `.env.example`:

```text
GEMINI_API_KEY=replace-with-google-ai-studio-key
GMAIL_CREDENTIALS_PATH=credentials/gmail_client_secret.json
GMAIL_TOKEN_PATH=credentials/gmail_token.json
```

Write `.dockerignore`:

```dockerignore
.venv
.env
.git
.pytest_cache
.ruff_cache
credentials
data/*.sqlite3
data/*.sqlite3-*
outputs
dist
build
```

- [ ] **Step 4: Add Dockerfile**

Write:

```dockerfile
FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends poppler-utils ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml uv.lock* README.md ./
COPY src ./src

RUN uv sync --frozen --no-dev || uv sync --no-dev

COPY data ./data

ENTRYPOINT ["uv", "run", "resume-bot"]
CMD ["status"]
```

- [ ] **Step 5: Add minimal package entrypoints**

Write `src/resume_bot/__init__.py`:

```python
"""Recruiter outreach bot."""

__version__ = "0.1.0"
```

Write `src/resume_bot/__main__.py`:

```python
from resume_bot.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
```

Write `src/resume_bot/cli.py`:

```python
from __future__ import annotations

import argparse


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="resume-bot")
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("status", help="Show outreach ledger status")

    run_parser = subparsers.add_parser("run", help="Process recruiters")
    run_parser.add_argument("--limit", type=int, default=5)
    run_parser.add_argument("--dry-run", action="store_true", default=True)
    run_parser.add_argument("--send", action="store_true")

    retry_parser = subparsers.add_parser("retry", help="Retry one recruiter by email")
    retry_parser.add_argument("--email", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "status":
        print("Status ledger is not initialized yet.")
        return 0
    if args.command == "run":
        mode = "send" if args.send else "dry-run"
        print(f"Run requested: limit={args.limit}, mode={mode}")
        return 0
    if args.command == "retry":
        print(f"Retry requested for {args.email}")
        return 0
    parser.error(f"Unsupported command: {args.command}")
    return 2
```

- [ ] **Step 6: Add initial README**

Write:

```markdown
# Resume Bot

Python CLI for recruiter outreach. It reads recruiter contacts from an XLSX file, extracts resume text from a PDF, finds relevant roles, drafts short personalized emails with Gemini, tracks progress in SQLite, and sends through Gmail only after approval.

## Setup

```bash
uv sync
cp .env.example .env
```

Set `GEMINI_API_KEY` in `.env` or your shell.

Place Gmail OAuth client credentials at:

```text
credentials/gmail_client_secret.json
```

## Commands

```bash
uv run resume-bot status
uv run resume-bot run --limit 5 --dry-run
uv run resume-bot run --limit 5 --send
uv run resume-bot retry --email someone@example.com
```

## Docker

```bash
docker build -t resume-bot .
docker run --rm -it --env-file .env -v "$PWD/credentials:/app/credentials" -v "$PWD/data:/app/data" resume-bot status
```
```

- [ ] **Step 7: Sync dependencies**

Run:

```bash
uv sync
```

Expected: dependencies install and `uv.lock` is created.

- [ ] **Step 8: Verify CLI starts**

Run:

```bash
uv run resume-bot status
```

Expected:

```text
Status ledger is not initialized yet.
```

- [ ] **Step 9: Commit or record Git blocker**

Run:

```bash
git status --short
```

Expected in a normal repository: new project files are shown. If Git remains unavailable because `.git` is read-only and empty, record the blocker in the final handoff and continue without committing.

## Task 2: Data Models And Contact Parsing

**Files:**
- Create: `src/resume_bot/models.py`
- Create: `src/resume_bot/contacts.py`
- Create: `tests/test_contacts.py`

- [ ] **Step 1: Write failing contact parsing tests**

Write `tests/test_contacts.py`:

```python
from pathlib import Path

from resume_bot.contacts import load_contacts


WORKBOOK = Path("data/Recruiters_Consultants_VICandNSW.xlsx")


def test_load_contacts_reads_real_workbook_first_row():
    contacts = load_contacts(WORKBOOK)

    first = contacts[0]
    assert len(contacts) == 500
    assert first.row_number == 2
    assert first.first_name == "Terri"
    assert first.last_name == "Kennie"
    assert first.company == "Arinco"
    assert first.email == "terri.kennie@arinco.com.au"
    assert first.linkedin_url == "https://www.linkedin.com/in/terri-kennie/"
    assert first.company_website == "https://arinco.com.au"
    assert "Talent Acquisition" in first.job_title
    assert "Artificial Intelligence Company" in first.company_description


def test_contact_key_prefers_email():
    first = load_contacts(WORKBOOK)[0]

    assert first.contact_key == "terri.kennie@arinco.com.au"
```

- [ ] **Step 2: Run tests to verify failure**

Run:

```bash
uv run pytest tests/test_contacts.py -v
```

Expected: FAIL because `resume_bot.contacts` and `resume_bot.models` do not exist.

- [ ] **Step 3: Implement models**

Write `src/resume_bot/models.py`:

```python
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime


PENDING = "pending"
RESEARCHED = "researched"
DRAFTED = "drafted"
SENT = "sent"
SKIPPED = "skipped"
FAILED = "failed"

ALL_STATUSES = {PENDING, RESEARCHED, DRAFTED, SENT, SKIPPED, FAILED}


def utc_now_iso() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat()


@dataclass(frozen=True)
class Contact:
    row_number: int
    first_name: str
    last_name: str
    company: str
    email: str
    linkedin_url: str = ""
    company_linkedin_url: str = ""
    company_website: str = ""
    location: str = ""
    job_title: str = ""
    expertise: str = ""
    profile_summary: str = ""
    company_domain: str = ""
    company_description: str = ""

    @property
    def full_name(self) -> str:
        return " ".join(part for part in [self.first_name, self.last_name] if part).strip()

    @property
    def contact_key(self) -> str:
        if self.email:
            return self.email.strip().lower()
        return f"{self.full_name}|{self.company}|row:{self.row_number}".lower()


@dataclass(frozen=True)
class Role:
    title: str
    url: str
    source: str
    snippet: str = ""
    score: int = 0


@dataclass(frozen=True)
class ResearchResult:
    roles: list[Role] = field(default_factory=list)
    pages_scanned: list[str] = field(default_factory=list)
    status: str = RESEARCHED
    error: str = ""


@dataclass(frozen=True)
class EmailDraft:
    subject: str
    body: str
    model: str
```

- [ ] **Step 4: Implement workbook parser**

Write `src/resume_bot/contacts.py`:

```python
from __future__ import annotations

from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from resume_bot.models import Contact


HEADER_ALIASES = {
    "work_email": "email",
    "linkedin": "linkedin_url",
    "company_linkedin": "company_linkedin_url",
}


def _clean(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _normalized_headers(raw_headers: list[Any]) -> list[str]:
    headers: list[str] = []
    for header in raw_headers:
        normalized = _clean(header).lower()
        headers.append(HEADER_ALIASES.get(normalized, normalized))
    return headers


def load_contacts(path: str | Path) -> list[Contact]:
    workbook_path = Path(path)
    wb = load_workbook(workbook_path, read_only=True, data_only=True)
    ws = wb[wb.sheetnames[0]]

    rows = ws.iter_rows(values_only=True)
    headers = _normalized_headers(list(next(rows)))
    contacts: list[Contact] = []

    for row_index, row in enumerate(rows, start=2):
        record = dict(zip(headers, row, strict=False))
        contact = Contact(
            row_number=row_index,
            first_name=_clean(record.get("first_name")),
            last_name=_clean(record.get("last_name")),
            company=_clean(record.get("company")),
            email=_clean(record.get("email")),
            linkedin_url=_clean(record.get("linkedin_url")),
            company_linkedin_url=_clean(record.get("company_linkedin_url")),
            company_website=_clean(record.get("company_website")),
            location=_clean(record.get("location")),
            job_title=_clean(record.get("job_title")),
            expertise=_clean(record.get("expertise")),
            profile_summary=_clean(record.get("profile_summary")),
            company_domain=_clean(record.get("company_domain")),
            company_description=_clean(record.get("company_description")),
        )
        contacts.append(contact)

    return contacts
```

- [ ] **Step 5: Run contact tests**

Run:

```bash
uv run pytest tests/test_contacts.py -v
```

Expected: PASS.

## Task 3: Resume Extraction

**Files:**
- Create: `src/resume_bot/resume.py`
- Create: `tests/test_resume.py`

- [ ] **Step 1: Write failing resume tests**

Write `tests/test_resume.py`:

```python
from pathlib import Path
from subprocess import CompletedProcess

import pytest

from resume_bot.resume import extract_resume_text


def test_extract_resume_text_from_real_pdf():
    text = extract_resume_text(Path("data/Mridini_Sehgal_CV_General_Preview.pdf"))

    assert "MRIDINI SEHGAL" in text
    assert "Marketing Assistant | TMX Transform" in text
    assert "SKILLS" in text


def test_extract_resume_text_raises_clear_error_when_pdftotext_fails(monkeypatch, tmp_path):
    pdf = tmp_path / "resume.pdf"
    pdf.write_bytes(b"not a real pdf")

    def fake_run(*args, **kwargs):
        return CompletedProcess(args=args, returncode=1, stdout="", stderr="bad pdf")

    monkeypatch.setattr("subprocess.run", fake_run)

    with pytest.raises(RuntimeError, match="pdftotext failed"):
        extract_resume_text(pdf)
```

- [ ] **Step 2: Run tests to verify failure**

Run:

```bash
uv run pytest tests/test_resume.py -v
```

Expected: FAIL because `resume_bot.resume` does not exist.

- [ ] **Step 3: Implement resume extraction**

Write `src/resume_bot/resume.py`:

```python
from __future__ import annotations

from pathlib import Path
import subprocess


def extract_resume_text(path: str | Path) -> str:
    pdf_path = Path(path)
    if not pdf_path.exists():
        raise FileNotFoundError(f"Resume PDF not found: {pdf_path}")

    result = subprocess.run(
        ["pdftotext", str(pdf_path), "-"],
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"pdftotext failed for {pdf_path}: {result.stderr.strip()}")

    text = "\n".join(line.rstrip() for line in result.stdout.splitlines())
    text = "\n".join(line for line in text.splitlines() if line.strip())
    if not text:
        raise RuntimeError(f"No text extracted from resume PDF: {pdf_path}")
    return text
```

- [ ] **Step 4: Run resume tests**

Run:

```bash
uv run pytest tests/test_resume.py -v
```

Expected: PASS.

## Task 4: SQLite Status Ledger

**Files:**
- Create: `src/resume_bot/cache.py`
- Create: `tests/test_cache.py`

- [ ] **Step 1: Write failing ledger tests**

Write `tests/test_cache.py`:

```python
from resume_bot.cache import Ledger
from resume_bot.models import Contact, DRAFTED, SENT


def make_contact(email: str = "person@example.com") -> Contact:
    return Contact(
        row_number=2,
        first_name="First",
        last_name="Last",
        company="Example Co",
        email=email,
        linkedin_url="https://www.linkedin.com/in/example/",
    )


def test_upsert_contact_creates_pending_row(tmp_path):
    ledger = Ledger(tmp_path / "bot.sqlite3")
    ledger.upsert_contact(make_contact())

    record = ledger.get_contact("person@example.com")
    assert record["status"] == "pending"
    assert record["company"] == "Example Co"


def test_mark_drafted_and_sent(tmp_path):
    ledger = Ledger(tmp_path / "bot.sqlite3")
    contact = make_contact()
    ledger.upsert_contact(contact)
    ledger.mark_drafted(contact.contact_key, "Hello", "Body", "gemini-3.5-flash")
    ledger.mark_sent(contact.contact_key, "gmail-message-id")

    record = ledger.get_contact(contact.contact_key)
    assert record["status"] == SENT
    assert record["draft_subject"] == "Hello"
    assert record["gmail_message_id"] == "gmail-message-id"
    assert record["drafted_at"]
    assert record["sent_at"]


def test_status_counts(tmp_path):
    ledger = Ledger(tmp_path / "bot.sqlite3")
    first = make_contact("first@example.com")
    second = make_contact("second@example.com")
    ledger.upsert_contact(first)
    ledger.upsert_contact(second)
    ledger.mark_drafted(first.contact_key, "Subject", "Body", "gemini-3.5-flash")

    counts = ledger.status_counts()
    assert counts[DRAFTED] == 1
    assert counts["pending"] == 1
```

- [ ] **Step 2: Run tests to verify failure**

Run:

```bash
uv run pytest tests/test_cache.py -v
```

Expected: FAIL because `resume_bot.cache` does not exist.

- [ ] **Step 3: Implement SQLite ledger**

Write `src/resume_bot/cache.py`:

```python
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from resume_bot.models import Contact, DRAFTED, FAILED, PENDING, RESEARCHED, SENT, SKIPPED, utc_now_iso


class Ledger:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS contacts (
                    contact_key TEXT PRIMARY KEY,
                    row_number INTEGER NOT NULL,
                    first_name TEXT NOT NULL,
                    last_name TEXT NOT NULL,
                    company TEXT NOT NULL,
                    email TEXT NOT NULL,
                    linkedin_url TEXT NOT NULL,
                    company_website TEXT NOT NULL,
                    status TEXT NOT NULL,
                    pages_scanned_json TEXT NOT NULL DEFAULT '[]',
                    roles_json TEXT NOT NULL DEFAULT '[]',
                    draft_subject TEXT NOT NULL DEFAULT '',
                    draft_body TEXT NOT NULL DEFAULT '',
                    gemini_model TEXT NOT NULL DEFAULT '',
                    gmail_message_id TEXT NOT NULL DEFAULT '',
                    error TEXT NOT NULL DEFAULT '',
                    first_seen_at TEXT NOT NULL,
                    researched_at TEXT NOT NULL DEFAULT '',
                    drafted_at TEXT NOT NULL DEFAULT '',
                    sent_at TEXT NOT NULL DEFAULT '',
                    skipped_at TEXT NOT NULL DEFAULT '',
                    failed_at TEXT NOT NULL DEFAULT ''
                )
                """
            )

    def upsert_contact(self, contact: Contact) -> None:
        now = utc_now_iso()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO contacts (
                    contact_key, row_number, first_name, last_name, company, email,
                    linkedin_url, company_website, status, first_seen_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(contact_key) DO UPDATE SET
                    row_number = excluded.row_number,
                    first_name = excluded.first_name,
                    last_name = excluded.last_name,
                    company = excluded.company,
                    email = excluded.email,
                    linkedin_url = excluded.linkedin_url,
                    company_website = excluded.company_website
                """,
                (
                    contact.contact_key,
                    contact.row_number,
                    contact.first_name,
                    contact.last_name,
                    contact.company,
                    contact.email,
                    contact.linkedin_url,
                    contact.company_website,
                    PENDING,
                    now,
                ),
            )

    def get_contact(self, contact_key: str) -> dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM contacts WHERE contact_key = ?",
                (contact_key.lower(),),
            ).fetchone()
        if row is None:
            raise KeyError(contact_key)
        return dict(row)

    def mark_researched(self, contact_key: str, pages: list[str], roles: list[dict[str, Any]]) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE contacts
                SET status = ?, pages_scanned_json = ?, roles_json = ?, researched_at = ?, error = ''
                WHERE contact_key = ?
                """,
                (RESEARCHED, json.dumps(pages), json.dumps(roles), utc_now_iso(), contact_key),
            )

    def mark_drafted(self, contact_key: str, subject: str, body: str, model: str) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE contacts
                SET status = ?, draft_subject = ?, draft_body = ?, gemini_model = ?, drafted_at = ?, error = ''
                WHERE contact_key = ?
                """,
                (DRAFTED, subject, body, model, utc_now_iso(), contact_key),
            )

    def mark_sent(self, contact_key: str, gmail_message_id: str) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE contacts
                SET status = ?, gmail_message_id = ?, sent_at = ?, error = ''
                WHERE contact_key = ?
                """,
                (SENT, gmail_message_id, utc_now_iso(), contact_key),
            )

    def mark_skipped(self, contact_key: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE contacts SET status = ?, skipped_at = ? WHERE contact_key = ?",
                (SKIPPED, utc_now_iso(), contact_key),
            )

    def mark_failed(self, contact_key: str, error: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE contacts SET status = ?, error = ?, failed_at = ? WHERE contact_key = ?",
                (FAILED, error, utc_now_iso(), contact_key),
            )

    def status_counts(self) -> dict[str, int]:
        with self._connect() as conn:
            rows = conn.execute("SELECT status, COUNT(*) AS count FROM contacts GROUP BY status").fetchall()
        counts = {PENDING: 0, RESEARCHED: 0, DRAFTED: 0, SENT: 0, SKIPPED: 0, FAILED: 0}
        counts.update({row["status"]: row["count"] for row in rows})
        return counts

    def next_contacts(self, limit: int, status: str = PENDING) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM contacts WHERE status = ? ORDER BY row_number LIMIT ?",
                (status, limit),
            ).fetchall()
        return [dict(row) for row in rows]
```

- [ ] **Step 4: Run ledger tests**

Run:

```bash
uv run pytest tests/test_cache.py -v
```

Expected: PASS.

## Task 5: Role Search, Filtering, And Ranking

**Files:**
- Create: `src/resume_bot/roles.py`
- Create: `src/resume_bot/search.py`
- Create: `tests/test_roles.py`

- [ ] **Step 1: Write failing role tests**

Write `tests/test_roles.py`:

```python
from resume_bot.models import Contact
from resume_bot.roles import build_role_queries, filter_and_rank_roles
from resume_bot.search import SearchResult


def make_contact() -> Contact:
    return Contact(
        row_number=2,
        first_name="Terri",
        last_name="Kennie",
        company="Arinco",
        email="terri.kennie@arinco.com.au",
        company_website="https://arinco.com.au",
        location="Victoria, Melbourne",
    )


def test_build_role_queries_includes_linkedin_and_company_careers():
    queries = build_role_queries(make_contact())

    assert any("site:linkedin.com/jobs" in query for query in queries)
    assert any("Arinco careers" in query for query in queries)
    assert any("marketing coordinator" in query.lower() for query in queries)
    assert any("graduate" in query.lower() for query in queries)


def test_filter_and_rank_roles_keeps_relevant_roles():
    results = [
        SearchResult("Marketing Coordinator", "https://example.com/job1", "campaigns and CRM"),
        SearchResult("Senior Cloud Engineer", "https://example.com/job2", "kubernetes"),
        SearchResult("Graduate Business Analyst", "https://example.com/job3", "entry level analyst"),
    ]

    roles = filter_and_rank_roles(results)

    assert [role.title for role in roles] == ["Marketing Coordinator", "Graduate Business Analyst"]
    assert roles[0].score > roles[1].score
```

- [ ] **Step 2: Run tests to verify failure**

Run:

```bash
uv run pytest tests/test_roles.py -v
```

Expected: FAIL because modules do not exist.

- [ ] **Step 3: Implement search result model and free adapter**

Write `src/resume_bot/search.py`:

```python
from __future__ import annotations

from dataclasses import dataclass
import time

from ddgs import DDGS


@dataclass(frozen=True)
class SearchResult:
    title: str
    url: str
    snippet: str = ""


class FreeSearchProvider:
    def __init__(self, delay_seconds: float = 3.0, max_results: int = 5) -> None:
        self.delay_seconds = delay_seconds
        self.max_results = max_results

    def search(self, query: str) -> list[SearchResult]:
        time.sleep(self.delay_seconds)
        results: list[SearchResult] = []
        with DDGS() as ddgs:
            for item in ddgs.text(query, max_results=self.max_results):
                title = str(item.get("title", "")).strip()
                url = str(item.get("href", "") or item.get("url", "")).strip()
                snippet = str(item.get("body", "")).strip()
                if title and url:
                    results.append(SearchResult(title=title, url=url, snippet=snippet))
        return results
```

- [ ] **Step 4: Implement role matching**

Write `src/resume_bot/roles.py`:

```python
from __future__ import annotations

from resume_bot.models import Contact, ResearchResult, Role
from resume_bot.search import SearchResult


ROLE_KEYWORDS = {
    "marketing": 10,
    "communications": 10,
    "communication": 9,
    "brand": 9,
    "campaign": 9,
    "content": 8,
    "crm": 8,
    "proposal": 8,
    "bid": 8,
    "business analyst": 7,
    "analyst": 6,
    "project coordinator": 7,
    "coordinator": 6,
    "sales": 5,
    "business development": 6,
    "consulting": 5,
    "graduate": 5,
    "entry level": 5,
}

EXCLUDE_KEYWORDS = {
    "senior engineer",
    "software engineer",
    "cloud engineer",
    "nurse",
    "doctor",
    "accountant",
    "lawyer",
}


def build_role_queries(contact: Contact) -> list[str]:
    company = contact.company
    location_terms = "Melbourne Sydney Australia"
    return [
        f'site:linkedin.com/jobs "{company}" "marketing coordinator" {location_terms}',
        f'site:linkedin.com/jobs "{company}" "communications coordinator" {location_terms}',
        f'site:linkedin.com/jobs "{company}" "graduate" "business analyst" {location_terms}',
        f'site:linkedin.com/jobs "{company}" "project coordinator" {location_terms}',
        f'"{company}" careers "marketing coordinator" {location_terms}',
        f'"{company}" careers "communications" {location_terms}',
        f'"{company}" careers "graduate" "business analyst" {location_terms}',
    ]


def _score_result(result: SearchResult) -> int:
    haystack = f"{result.title} {result.snippet}".lower()
    if any(excluded in haystack for excluded in EXCLUDE_KEYWORDS):
        return 0
    return sum(weight for keyword, weight in ROLE_KEYWORDS.items() if keyword in haystack)


def filter_and_rank_roles(results: list[SearchResult], limit: int = 5) -> list[Role]:
    seen_urls: set[str] = set()
    roles: list[Role] = []
    for result in results:
        if result.url in seen_urls:
            continue
        seen_urls.add(result.url)
        score = _score_result(result)
        if score <= 0:
            continue
        source = "linkedin" if "linkedin.com/jobs" in result.url else "company"
        roles.append(
            Role(
                title=result.title,
                url=result.url,
                source=source,
                snippet=result.snippet,
                score=score,
            )
        )
    return sorted(roles, key=lambda role: role.score, reverse=True)[:limit]


def research_roles(contact: Contact, search_provider) -> ResearchResult:
    pages_scanned: list[str] = []
    raw_results: list[SearchResult] = []
    for query in build_role_queries(contact):
        pages_scanned.append(query)
        try:
            raw_results.extend(search_provider.search(query))
        except Exception as exc:
            return ResearchResult(
                roles=filter_and_rank_roles(raw_results),
                pages_scanned=pages_scanned,
                error=str(exc),
            )
    return ResearchResult(roles=filter_and_rank_roles(raw_results), pages_scanned=pages_scanned)
```

- [ ] **Step 5: Run role tests**

Run:

```bash
uv run pytest tests/test_roles.py -v
```

Expected: PASS.

## Task 6: Gemini Drafting

**Files:**
- Create: `src/resume_bot/gemini.py`
- Create: `tests/test_gemini.py`

- [ ] **Step 1: Write failing Gemini tests**

Write `tests/test_gemini.py`:

```python
from resume_bot.gemini import GeminiDraftClient, build_prompt, parse_draft_response
from resume_bot.models import Contact, Role


def make_contact() -> Contact:
    return Contact(
        row_number=2,
        first_name="Terri",
        last_name="Kennie",
        company="Arinco",
        email="terri.kennie@arinco.com.au",
        linkedin_url="https://www.linkedin.com/in/terri-kennie/",
        job_title="Talent Acquisition Specialist",
        profile_summary="A Talent Acquisition Lead with agency and inhouse experience.",
        company_description="Arinco helps customers with AI, Data, Cloud, Security and Digital Apps.",
    )


def test_build_prompt_includes_resume_contact_and_roles():
    prompt = build_prompt(
        contact=make_contact(),
        resume_text="MRIDINI SEHGAL\nMarketing Assistant\nHubSpot Salesforce Excel",
        roles=[Role("Marketing Coordinator", "https://example.com/job", "company", score=10)],
    )

    assert "Terri" in prompt
    assert "Arinco" in prompt
    assert "Marketing Coordinator" in prompt
    assert "MRIDINI SEHGAL" in prompt
    assert "Do not invent" in prompt


def test_parse_draft_response_accepts_subject_and_body():
    draft = parse_draft_response("Subject: Application for Marketing Coordinator\n\nHi Terri,\nBody")

    assert draft.subject == "Application for Marketing Coordinator"
    assert draft.body == "Hi Terri,\nBody"


def test_gemini_client_uses_fake_generate_function():
    client = GeminiDraftClient(
        api_key="fake",
        model="gemini-3.5-flash",
        generate_fn=lambda prompt: "Subject: Hello\n\nHi Terri,\nNice to meet you.",
    )

    draft = client.create_draft(make_contact(), "resume", [])

    assert draft.subject == "Hello"
    assert draft.body.startswith("Hi Terri")
```

- [ ] **Step 2: Run tests to verify failure**

Run:

```bash
uv run pytest tests/test_gemini.py -v
```

Expected: FAIL because `resume_bot.gemini` does not exist.

- [ ] **Step 3: Implement Gemini drafting**

Write `src/resume_bot/gemini.py`:

```python
from __future__ import annotations

from collections.abc import Callable

from google import genai

from resume_bot.models import Contact, EmailDraft, Role


DEFAULT_MODEL = "gemini-3.5-flash"


def build_prompt(contact: Contact, resume_text: str, roles: list[Role]) -> str:
    role_lines = "\n".join(
        f"- {role.title} ({role.source}): {role.url}\n  Evidence: {role.snippet}"
        for role in roles
    )
    if not role_lines:
        role_lines = "- No matching open role was found. Write speculative outreach."

    return f"""Write a concise recruiter outreach email.

Candidate resume:
{resume_text}

Recruiter:
- Name: {contact.full_name}
- First name: {contact.first_name}
- Email: {contact.email}
- LinkedIn: {contact.linkedin_url}
- Job title: {contact.job_title}
- Profile summary: {contact.profile_summary}

Company:
- Name: {contact.company}
- Website: {contact.company_website}
- Description: {contact.company_description}

Matching roles:
{role_lines}

Rules:
- Return exactly this format:
  Subject: <subject>

  <email body>
- Keep the body under 180 words.
- Address the recruiter by first name.
- Mention the attached CV.
- If a matching role exists, mention at most one strongest role by title.
- If no matching role exists, ask about suitable marketing, communications, business, graduate, or coordinator opportunities.
- Do not invent roles, personal relationships, recruiter claims, or company facts.
- Do not say the recruiter personally posted a role unless that is stated above.
- Sound warm, specific, and professional.
"""


def parse_draft_response(text: str, model: str = DEFAULT_MODEL) -> EmailDraft:
    stripped = text.strip()
    lines = stripped.splitlines()
    if not lines or not lines[0].lower().startswith("subject:"):
        raise ValueError("Gemini response must start with 'Subject:'")
    subject = lines[0].split(":", 1)[1].strip()
    body = "\n".join(lines[1:]).strip()
    if not subject:
        raise ValueError("Gemini response subject is empty")
    if not body:
        raise ValueError("Gemini response body is empty")
    return EmailDraft(subject=subject, body=body, model=model)


class GeminiDraftClient:
    def __init__(
        self,
        api_key: str,
        model: str = DEFAULT_MODEL,
        generate_fn: Callable[[str], str] | None = None,
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.generate_fn = generate_fn

    def _generate(self, prompt: str) -> str:
        if self.generate_fn is not None:
            return self.generate_fn(prompt)
        client = genai.Client(api_key=self.api_key)
        interaction = client.interactions.create(model=self.model, input=prompt)
        return interaction.output_text

    def create_draft(self, contact: Contact, resume_text: str, roles: list[Role]) -> EmailDraft:
        prompt = build_prompt(contact, resume_text, roles)
        return parse_draft_response(self._generate(prompt), model=self.model)
```

- [ ] **Step 4: Run Gemini tests**

Run:

```bash
uv run pytest tests/test_gemini.py -v
```

Expected: PASS.

## Task 7: Gmail MIME And Sending

**Files:**
- Create: `src/resume_bot/gmail.py`
- Create: `tests/test_gmail.py`

- [ ] **Step 1: Write failing Gmail MIME tests**

Write `tests/test_gmail.py`:

```python
import base64
from email import message_from_bytes

from resume_bot.gmail import create_raw_message


def test_create_raw_message_contains_pdf_attachment(tmp_path):
    pdf = tmp_path / "resume.pdf"
    pdf.write_bytes(b"%PDF fake")

    raw = create_raw_message(
        to_email="recruiter@example.com",
        from_email="me@example.com",
        subject="Hello",
        body="Hi there",
        attachment_path=pdf,
    )

    decoded = base64.urlsafe_b64decode(raw.encode())
    message = message_from_bytes(decoded)
    assert message["To"] == "recruiter@example.com"
    assert message["From"] == "me@example.com"
    assert message["Subject"] == "Hello"
    assert message.is_multipart()
    attachment_names = [
        part.get_filename()
        for part in message.walk()
        if part.get_content_disposition() == "attachment"
    ]
    assert attachment_names == ["resume.pdf"]
```

- [ ] **Step 2: Run tests to verify failure**

Run:

```bash
uv run pytest tests/test_gmail.py -v
```

Expected: FAIL because `resume_bot.gmail` does not exist.

- [ ] **Step 3: Implement Gmail utilities**

Write `src/resume_bot/gmail.py`:

```python
from __future__ import annotations

import base64
from email.message import EmailMessage
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build


SCOPES = ["https://www.googleapis.com/auth/gmail.send"]


def create_raw_message(
    to_email: str,
    from_email: str,
    subject: str,
    body: str,
    attachment_path: str | Path,
) -> str:
    attachment = Path(attachment_path)
    message = EmailMessage()
    message["To"] = to_email
    message["From"] = from_email
    message["Subject"] = subject
    message.set_content(body)
    message.add_attachment(
        attachment.read_bytes(),
        maintype="application",
        subtype="pdf",
        filename=attachment.name,
    )
    return base64.urlsafe_b64encode(message.as_bytes()).decode()


def load_credentials(client_secret_path: str | Path, token_path: str | Path) -> Credentials:
    token = Path(token_path)
    creds = Credentials.from_authorized_user_file(str(token), SCOPES) if token.exists() else None

    if creds and creds.valid:
        return creds
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    else:
        flow = InstalledAppFlow.from_client_secrets_file(str(client_secret_path), SCOPES)
        creds = flow.run_local_server(port=0)

    token.parent.mkdir(parents=True, exist_ok=True)
    token.write_text(creds.to_json())
    return creds


class GmailSender:
    def __init__(self, client_secret_path: str | Path, token_path: str | Path, from_email: str = "me") -> None:
        self.client_secret_path = Path(client_secret_path)
        self.token_path = Path(token_path)
        self.from_email = from_email

    def send(
        self,
        to_email: str,
        subject: str,
        body: str,
        attachment_path: str | Path,
    ) -> str:
        creds = load_credentials(self.client_secret_path, self.token_path)
        service = build("gmail", "v1", credentials=creds)
        raw = create_raw_message(to_email, self.from_email, subject, body, attachment_path)
        result = service.users().messages().send(userId="me", body={"raw": raw}).execute()
        return str(result["id"])
```

- [ ] **Step 4: Run Gmail tests**

Run:

```bash
uv run pytest tests/test_gmail.py -v
```

Expected: PASS.

## Task 8: Config And CLI Orchestration

**Files:**
- Create: `src/resume_bot/config.py`
- Modify: `src/resume_bot/cli.py`
- Create: `tests/test_cli.py`

- [ ] **Step 1: Write failing CLI tests**

Write `tests/test_cli.py`:

```python
from resume_bot.cli import main


def test_status_command_prints_counts(tmp_path, capsys):
    db = tmp_path / "bot.sqlite3"

    exit_code = main(["status", "--db", str(db)])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "pending: 0" in output
    assert "sent: 0" in output


def test_run_dry_run_limit_zero(capsys):
    exit_code = main(["run", "--limit", "0", "--dry-run"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "No contacts requested" in output
```

- [ ] **Step 2: Run tests to verify failure**

Run:

```bash
uv run pytest tests/test_cli.py -v
```

Expected: FAIL because CLI does not support `--db` and ledger counts yet.

- [ ] **Step 3: Implement config**

Write `src/resume_bot/config.py`:

```python
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AppConfig:
    input_path: Path = Path("data/Recruiters_Consultants_VICandNSW.xlsx")
    resume_path: Path = Path("data/Mridini_Sehgal_CV_General_Preview.pdf")
    db_path: Path = Path("data/resume_bot.sqlite3")
    gmail_credentials_path: Path = Path("credentials/gmail_client_secret.json")
    gmail_token_path: Path = Path("credentials/gmail_token.json")
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash"
    delay_seconds: float = 3.0


def config_from_env(db_path: str | None = None) -> AppConfig:
    return AppConfig(
        db_path=Path(db_path) if db_path else Path("data/resume_bot.sqlite3"),
        gmail_credentials_path=Path(
            os.getenv("GMAIL_CREDENTIALS_PATH", "credentials/gmail_client_secret.json")
        ),
        gmail_token_path=Path(os.getenv("GMAIL_TOKEN_PATH", "credentials/gmail_token.json")),
        gemini_api_key=os.getenv("GEMINI_API_KEY", ""),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash"),
    )
```

- [ ] **Step 4: Implement CLI orchestration**

Replace `src/resume_bot/cli.py` with:

```python
from __future__ import annotations

import argparse
from dataclasses import asdict

from resume_bot.cache import Ledger
from resume_bot.config import config_from_env
from resume_bot.contacts import load_contacts
from resume_bot.gemini import GeminiDraftClient
from resume_bot.gmail import GmailSender
from resume_bot.models import Contact, SENT
from resume_bot.resume import extract_resume_text
from resume_bot.roles import research_roles
from resume_bot.search import FreeSearchProvider


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="resume-bot")
    subparsers = parser.add_subparsers(dest="command", required=True)

    status_parser = subparsers.add_parser("status", help="Show outreach ledger status")
    status_parser.add_argument("--db", default=None)

    run_parser = subparsers.add_parser("run", help="Process recruiters")
    run_parser.add_argument("--input", default="data/Recruiters_Consultants_VICandNSW.xlsx")
    run_parser.add_argument("--resume", default="data/Mridini_Sehgal_CV_General_Preview.pdf")
    run_parser.add_argument("--db", default=None)
    run_parser.add_argument("--limit", type=int, default=5)
    run_parser.add_argument("--dry-run", action="store_true", default=True)
    run_parser.add_argument("--send", action="store_true")
    run_parser.add_argument("--only-status", default="pending")

    retry_parser = subparsers.add_parser("retry", help="Retry one recruiter by email")
    retry_parser.add_argument("--email", required=True)
    retry_parser.add_argument("--db", default=None)
    return parser


def _print_status(ledger: Ledger) -> None:
    counts = ledger.status_counts()
    for status in ["pending", "researched", "drafted", "sent", "skipped", "failed"]:
        print(f"{status}: {counts.get(status, 0)}")
    pending = ledger.next_contacts(limit=5, status="pending")
    if pending:
        print("\nNext pending contacts:")
        for row in pending:
            print(f"- {row['first_name']} {row['last_name']} at {row['company']} <{row['email']}>")


def _print_contact_header(contact: Contact) -> None:
    print("")
    print(f"Processing: {contact.full_name}, {contact.company}")
    print(f"Email: {contact.email}")
    print(f"Recruiter LinkedIn: {contact.linkedin_url or 'not provided'}")
    print(f"Company website: {contact.company_website or 'not provided'}")


def _approval_prompt() -> str:
    print("\n[s] send now")
    print("[e] edit before sending")
    print("[d] save draft only")
    print("[k] skip")
    print("[q] quit")
    return input("Choice: ").strip().lower()


def _process_contact(
    contact: Contact,
    ledger: Ledger,
    resume_text: str,
    gemini: GeminiDraftClient,
    search_provider: FreeSearchProvider,
    gmail: GmailSender | None,
    resume_path: str,
    send_enabled: bool,
) -> bool:
    _print_contact_header(contact)
    if not contact.email:
        print("Missing email; marking failed.")
        ledger.mark_failed(contact.contact_key, "Missing email")
        return True

    existing = ledger.get_contact(contact.contact_key)
    if existing["status"] == SENT:
        print("Already sent; skipping.")
        return True

    print("Scanning LinkedIn Jobs and company career pages...")
    research = research_roles(contact, search_provider)
    pages = research.pages_scanned
    roles = research.roles
    print("Pages scanned:")
    for page in pages:
        print(f"- {page}")
    if roles:
        print("Roles found:")
        for role in roles:
            print(f"- {role.title} - {role.url}")
    else:
        print("Roles found: none; drafting speculative outreach.")

    ledger.mark_researched(contact.contact_key, pages, [asdict(role) for role in roles])

    print("Crafting email with Gemini...")
    draft = gemini.create_draft(contact, resume_text, roles)
    ledger.mark_drafted(contact.contact_key, draft.subject, draft.body, draft.model)

    print("\nSubject:", draft.subject)
    print("")
    print(draft.body)

    choice = _approval_prompt()
    if choice == "q":
        return False
    if choice == "k":
        ledger.mark_skipped(contact.contact_key)
        print("Skipped.")
        return True
    if choice == "d" or not send_enabled:
        print("Draft saved in local ledger.")
        return True
    if choice == "e":
        print("Edit mode is terminal-based in v1. Paste revised body, then a single line with only END.")
        lines: list[str] = []
        while True:
            line = input()
            if line == "END":
                break
            lines.append(line)
        draft_body = "\n".join(lines).strip() or draft.body
        ledger.mark_drafted(contact.contact_key, draft.subject, draft_body, draft.model)
    else:
        draft_body = draft.body

    if choice == "s" or choice == "e":
        if gmail is None:
            print("Send requested, but Gmail is not configured.")
            return True
        message_id = gmail.send(contact.email, draft.subject, draft_body, resume_path)
        ledger.mark_sent(contact.contact_key, message_id)
        print(f"Sent. Gmail message id: {message_id}")
    return True


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    config = config_from_env(getattr(args, "db", None))
    ledger = Ledger(config.db_path)

    if args.command == "status":
        _print_status(ledger)
        return 0

    if args.command == "retry":
        print(f"Retry requested for {args.email}. Use run with --only-status failed after manually resetting status.")
        return 0

    if args.command == "run":
        if args.limit <= 0:
            print("No contacts requested because --limit is 0.")
            return 0

        contacts = load_contacts(args.input)
        for contact in contacts:
            ledger.upsert_contact(contact)

        resume_text = extract_resume_text(args.resume)
        gemini = GeminiDraftClient(api_key=config.gemini_api_key, model=config.gemini_model)
        search_provider = FreeSearchProvider(delay_seconds=config.delay_seconds)
        gmail = None
        send_enabled = bool(args.send)
        if send_enabled:
            gmail = GmailSender(config.gmail_credentials_path, config.gmail_token_path)

        pending_keys = {row["contact_key"] for row in ledger.next_contacts(args.limit, args.only_status)}
        selected = [contact for contact in contacts if contact.contact_key in pending_keys]
        for contact in selected:
            should_continue = _process_contact(
                contact=contact,
                ledger=ledger,
                resume_text=resume_text,
                gemini=gemini,
                search_provider=search_provider,
                gmail=gmail,
                resume_path=args.resume,
                send_enabled=send_enabled,
            )
            if not should_continue:
                break
        return 0

    parser.error(f"Unsupported command: {args.command}")
    return 2
```

- [ ] **Step 5: Run CLI tests**

Run:

```bash
uv run pytest tests/test_cli.py -v
```

Expected: PASS.

## Task 9: Documentation, Docker Verification, And Full Test Run

**Files:**
- Modify: `README.md`
- Modify: `docs/superpowers/specs/2026-06-25-recruiter-email-bot-design.md`

- [ ] **Step 1: Update README with real setup flow**

Replace `README.md` with:

```markdown
# Resume Bot

CLI bot for recruiter outreach. It reads contacts from `data/Recruiters_Consultants_VICandNSW.xlsx`, extracts resume text from `data/Mridini_Sehgal_CV_General_Preview.pdf`, searches LinkedIn Jobs and company career pages for relevant roles, drafts short personalized emails with Gemini, tracks progress in SQLite, and sends through Gmail only after explicit approval.

## Requirements

- Python 3.12
- uv
- `pdftotext` from poppler
- Gemini API key
- Gmail OAuth client credentials

## Local Setup

```bash
uv sync
cp .env.example .env
```

Set:

```text
GEMINI_API_KEY=...
GMAIL_CREDENTIALS_PATH=credentials/gmail_client_secret.json
GMAIL_TOKEN_PATH=credentials/gmail_token.json
```

Install `pdftotext` if needed:

```bash
sudo apt-get install poppler-utils
```

## Commands

Show progress:

```bash
uv run resume-bot status
```

Dry-run a small batch:

```bash
uv run resume-bot run --limit 5 --dry-run
```

Send with per-recruiter approval:

```bash
uv run resume-bot run --limit 5 --send
```

The bot skips contacts already marked `sent`.

## Docker

```bash
docker build -t resume-bot .
docker run --rm -it --env-file .env -v "$PWD/credentials:/app/credentials" -v "$PWD/data:/app/data" resume-bot status
```

For interactive approval:

```bash
docker run --rm -it --env-file .env -v "$PWD/credentials:/app/credentials" -v "$PWD/data:/app/data" resume-bot run --limit 5 --dry-run
```

## Safety

- v1 never sends without an approval prompt.
- Search failures produce speculative drafts instead of stopping the run.
- Sent/skipped/failed statuses are stored in `data/resume_bot.sqlite3`.
- The source XLSX and resume PDF are not modified.
```

- [ ] **Step 2: Append implementation note to design spec**

Append to `docs/superpowers/specs/2026-06-25-recruiter-email-bot-design.md`:

```markdown

## Implementation Note

The project is implemented as a `uv`-managed Python package using a `src/` layout. Docker support uses a uv Python base image and installs `poppler-utils` so the same `pdftotext` resume extraction path works locally and in containers.
```

- [ ] **Step 3: Run lint**

Run:

```bash
uv run ruff check .
```

Expected: PASS.

- [ ] **Step 4: Run all tests**

Run:

```bash
uv run pytest -v
```

Expected: PASS.

- [ ] **Step 5: Run manual dry-run smoke command**

Run:

```bash
uv run resume-bot run --limit 0 --dry-run
```

Expected:

```text
No contacts requested because --limit is 0.
```

- [ ] **Step 6: Build Docker image**

Run:

```bash
docker build -t resume-bot .
```

Expected: image builds successfully.

- [ ] **Step 7: Run Docker status command**

Run:

```bash
docker run --rm -it -v "$PWD/data:/app/data" resume-bot status
```

Expected: status counts print without crashing.

- [ ] **Step 8: Commit or record Git blocker**

Run:

```bash
git status --short
```

If Git is usable:

```bash
git add .
git commit -m "feat: add recruiter email bot"
```

If Git remains unavailable because `.git` is read-only and empty, record that implementation is complete but commits are blocked by repository state.

## Self-Review

- Spec coverage: uv initialization, Docker support, contact parsing, resume extraction, role search, Gemini drafting, Gmail sending, approval prompts, and SQLite tracking are covered by tasks.
- Placeholder scan: the plan includes concrete files, commands, and code for each task.
- Type consistency: shared dataclasses are defined in `models.py` before later tasks use them; CLI imports match the module names defined by earlier tasks.
