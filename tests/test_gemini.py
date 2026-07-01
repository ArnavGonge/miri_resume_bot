from resume_bot.gemini import build_prompt, parse_draft_response
from resume_bot.models import Contact, ResearchResult, RoleMatch


def test_build_prompt_mentions_roles_and_company() -> None:
    contact = Contact(
        row_number=2,
        first_name="Sam",
        last_name="Lee",
        company="Northwind",
        work_email="sam@example.com",
        linkedin="https://linkedin.com/in/sam",
    )
    research = ResearchResult(
        recruiter_url=contact.linkedin,
        company_linkedin_url="",
        company_website_url="",
        pages_scanned=["https://northwind.example.com/careers"],
        roles_found=[
            RoleMatch(
                title="CRM Coordinator",
                url="https://example.com/job",
                source="ddgs",
                snippet="CRM and lifecycle role",
                score=2,
                matched_terms=["crm", "coordinator"],
            )
        ],
        search_queries=[],
    )
    prompt = build_prompt(contact, research, "Resume body")
    assert "Northwind" in prompt
    assert "CRM Coordinator" in prompt
    assert "entry-level to 1-2 levels above entry" in prompt
    assert "senior, manager, lead, head, director" in prompt


def test_parse_draft_response_accepts_json() -> None:
    draft = parse_draft_response('{"subject":"Hello","body":"Test body"}')
    assert draft.subject == "Hello"
    assert draft.body == "Test body"
