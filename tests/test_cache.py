import json
from pathlib import Path

from resume_bot.cache import Ledger
from resume_bot.models import Contact, DraftEmail, ResearchResult, RoleMatch


def sample_contact() -> Contact:
    return Contact(
        row_number=2,
        first_name="Ada",
        last_name="Lovelace",
        company="Analytical Engines",
        work_email="ada@example.com",
        linkedin="https://linkedin.com/in/ada",
        company_linkedin="https://linkedin.com/company/analytical-engines",
        company_website="https://analytical.example.com",
    )


def test_ledger_status_flow(tmp_path: Path) -> None:
    ledger = Ledger(tmp_path / "bot.sqlite3")
    contact = sample_contact()
    ledger.upsert_contact(contact)
    record = ledger.get_record(contact.key)
    assert record is not None
    assert record["status"] == "pending"

    research = ResearchResult(
        recruiter_url=contact.linkedin,
        company_linkedin_url=contact.company_linkedin,
        company_website_url=contact.company_website,
        pages_scanned=["https://analytical.example.com/careers"],
        roles_found=[
            RoleMatch(
                title="Marketing Analyst",
                url="https://example.com/job/1",
                source="ddgs",
                snippet="Marketing analyst role",
                score=2,
                matched_terms=["marketing", "analyst"],
            )
        ],
        search_queries=["query"],
    )
    ledger.mark_researched(contact.key, research)
    draft = DraftEmail(subject="Hello", body="Body")
    ledger.mark_drafted(contact.key, draft)
    ledger.mark_sent(contact.key, "gmail-123", draft)

    record = ledger.get_record(contact.key)
    assert record is not None
    assert record["status"] == "sent"
    assert record["gmail_message_id"] == "gmail-123"
    roles = json.loads(record["roles_found_json"])
    assert roles[0]["title"] == "Marketing Analyst"
    counts = ledger.status_counts()
    assert counts["sent"] == 1
    ledger.close()
