from __future__ import annotations

from dataclasses import dataclass, field

STATUS_PENDING = "pending"
STATUS_RESEARCHED = "researched"
STATUS_DRAFTED = "drafted"
STATUS_APPROVED = "approved"
STATUS_TEST_SENT = "test_sent"
STATUS_SENT = "sent"
STATUS_SKIPPED = "skipped"
STATUS_DENIED = "denied"
STATUS_FAILED = "failed"

ACTIVE_STATUSES = (
    STATUS_PENDING,
    STATUS_RESEARCHED,
    STATUS_DRAFTED,
    STATUS_APPROVED,
    STATUS_TEST_SENT,
    STATUS_SENT,
    STATUS_SKIPPED,
    STATUS_DENIED,
    STATUS_FAILED,
)


@dataclass(slots=True)
class Contact:
    row_number: int
    first_name: str
    last_name: str
    company: str
    work_email: str
    linkedin: str = ""
    company_linkedin: str = ""
    company_website: str = ""
    country: str = ""
    phone_number: str = ""
    location: str = ""
    job_title: str = ""
    expertise: str = ""
    languages: str = ""
    profile_summary: str = ""
    company_domain: str = ""
    company_country: str = ""
    company_location: str = ""
    job_title_current_company: str = ""
    company_description: str = ""
    industry: str = ""

    @property
    def full_name(self) -> str:
        return " ".join(part for part in (self.first_name, self.last_name) if part).strip()

    @property
    def key(self) -> str:
        if self.work_email:
            return self.work_email.strip().lower()
        parts = [self.first_name, self.last_name, self.company]
        return "|".join(part.strip().lower() for part in parts if part.strip())


@dataclass(slots=True)
class SearchResult:
    title: str
    url: str
    snippet: str = ""
    source: str = ""


@dataclass(slots=True)
class RoleMatch:
    title: str
    url: str
    source: str
    snippet: str
    score: int
    matched_terms: list[str] = field(default_factory=list)


@dataclass(slots=True)
class ResearchResult:
    recruiter_url: str
    company_linkedin_url: str
    company_website_url: str
    pages_scanned: list[str] = field(default_factory=list)
    roles_found: list[RoleMatch] = field(default_factory=list)
    search_queries: list[str] = field(default_factory=list)


@dataclass(slots=True)
class DraftEmail:
    subject: str
    body: str


@dataclass(slots=True)
class LedgerRecord:
    contact_key: str
    status: str
    latest_subject: str = ""
    latest_body: str = ""
    roles_found_json: str = "[]"
    pages_scanned_json: str = "[]"
    gmail_message_id: str = ""
    error_message: str = ""
