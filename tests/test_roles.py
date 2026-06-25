from ddgs.exceptions import DDGSException, TimeoutException

from resume_bot.models import Contact, SearchResult
from resume_bot.roles import build_queries, rank_role_results, research_contact
from resume_bot.search import FreeSearchProvider


def test_build_queries_include_company_and_domain() -> None:
    contact = Contact(
        row_number=2,
        first_name="Jane",
        last_name="Doe",
        company="Acme",
        work_email="jane@example.com",
        company_website="https://www.acme.com.au",
    )
    queries = build_queries(contact)
    assert any("linkedin.com/jobs/view" in query for query in queries)
    assert any("site:acme.com.au" in query for query in queries)


def test_rank_role_results_filters_relevant_roles() -> None:
    ranked = rank_role_results(
        [
            SearchResult(
                title="Marketing Coordinator",
                url="https://example.com/role-1",
                snippet="Brand and content support",
                source="ddgs",
            ),
            SearchResult(
                title="Senior Software Engineer",
                url="https://example.com/role-2",
                snippet="Backend distributed systems",
                source="ddgs",
            ),
        ]
    )
    assert len(ranked) == 1
    assert ranked[0].title == "Marketing Coordinator"


def test_free_search_provider_returns_empty_results_on_timeout(monkeypatch) -> None:
    class FakeDDGS:
        def __init__(self, *args, **kwargs) -> None:
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def text(self, query: str, **kwargs):
            raise TimeoutException("timed out")

    monkeypatch.setattr("resume_bot.search.DDGS", FakeDDGS)
    provider = FreeSearchProvider()
    assert provider.search("site:linkedin.com/jobs test") == []


def test_free_search_provider_treats_no_results_as_normal(monkeypatch, caplog) -> None:
    class FakeDDGS:
        def __init__(self, *args, **kwargs) -> None:
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def text(self, query: str, **kwargs):
            raise DDGSException("No results found.")

    monkeypatch.setattr("resume_bot.search.DDGS", FakeDDGS)
    provider = FreeSearchProvider()
    assert provider.search("site:linkedin.com/jobs test") == []
    assert not [record for record in caplog.records if record.levelname == "WARNING"]


def test_research_contact_keeps_only_active_company_jobs() -> None:
    contact = Contact(
        row_number=2,
        first_name="Terri",
        last_name="Kennie",
        company="Arinco",
        work_email="terri.kennie@arinco.com.au",
        company_linkedin="https://www.linkedin.com/company/arincoau/",
        company_website="https://arinco.com.au",
    )

    class FakeSearchProvider:
        def search(self, query: str, max_results: int = 5) -> list[SearchResult]:
            return [
                SearchResult(
                    title="Forcast Official hiring Marketing and Communications Coordinator",
                    url="https://linkedin.com/jobs/view/forcast",
                    snippet="Marketing and brand role",
                    source="ddgs",
                ),
                SearchResult(
                    title="Arinco hiring Marketing Specialist in Melbourne",
                    url="https://linkedin.com/jobs/view/arinco-live",
                    snippet="Marketing specialist role",
                    source="ddgs",
                ),
                SearchResult(
                    title="Arinco hiring CRM Coordinator in Melbourne",
                    url="https://linkedin.com/jobs/view/arinco-stale",
                    snippet="CRM coordinator role",
                    source="ddgs",
                ),
                SearchResult(
                    title="Siemens hiring Technology Marketing Professional",
                    url="https://linkedin.com/jobs/view/siemens",
                    snippet="Marketing role",
                    source="ddgs",
                ),
            ]

    class FakeUrlChecker:
        def is_active(self, url: str) -> bool:
            return url == "https://linkedin.com/jobs/view/arinco-live"

    research = research_contact(contact, FakeSearchProvider(), url_checker=FakeUrlChecker())

    assert [role.title for role in research.roles_found] == [
        "Arinco hiring Marketing Specialist in Melbourne"
    ]
