from __future__ import annotations

from urllib.parse import urlparse

from resume_bot.models import Contact, ResearchResult, RoleMatch, SearchResult
from resume_bot.search import SearchProvider, UrlChecker

ROLE_TERMS = [
    "marketing",
    "communications",
    "brand",
    "crm",
    "content",
    "copywriter",
    "proposal",
    "bid",
    "analytics",
    "analyst",
    "business analyst",
    "project coordinator",
    "project support",
    "sales support",
    "business development",
    "consulting support",
    "graduate",
    "entry level",
]


def research_contact(
    contact: Contact,
    search_provider: SearchProvider,
    max_results: int = 5,
    url_checker: UrlChecker | None = None,
) -> ResearchResult:
    pages_scanned = [
        value
        for value in (contact.linkedin, contact.company_linkedin, contact.company_website)
        if value
    ]
    queries = build_queries(contact)
    candidates: dict[str, SearchResult] = {}
    for query in queries:
        for result in search_provider.search(query, max_results=max_results):
            candidates.setdefault(result.url, result)
    company_results = [
        result
        for result in candidates.values()
        if is_company_role_result(result, contact)
    ]
    if url_checker is not None:
        company_results = [
            result for result in company_results if url_checker.is_active(result.url)
        ]
    ranked_roles = rank_role_results(company_results)
    pages_scanned.extend(role.url for role in ranked_roles)
    return ResearchResult(
        recruiter_url=contact.linkedin,
        company_linkedin_url=contact.company_linkedin,
        company_website_url=contact.company_website,
        pages_scanned=_dedupe_strings(pages_scanned),
        roles_found=ranked_roles,
        search_queries=queries,
    )


def build_queries(contact: Contact) -> list[str]:
    company = contact.company.strip()
    domain = _domain_for_search(contact.company_website)
    keyword_groups = [
        "marketing OR communications OR brand",
        "crm OR content OR analytics",
        "\"business analyst\" OR \"project coordinator\"",
        "\"graduate\" OR \"entry level\" OR \"sales support\" OR \"business development\"",
    ]
    queries: list[str] = []
    linkedin_company_jobs_url = _linkedin_company_jobs_url(contact.company_linkedin)
    if linkedin_company_jobs_url:
        queries.append(f'"{linkedin_company_jobs_url}" "{company}" jobs')
    for group in keyword_groups:
        queries.append(f'site:linkedin.com/jobs/view "{company} hiring" ({group}) Australia')
        if domain:
            queries.append(f'site:{domain} careers jobs "{company}" ({group})')
        else:
            queries.append(f'"{company}" careers jobs ({group})')
    return queries


def rank_role_results(results: list[SearchResult] | tuple[SearchResult, ...]) -> list[RoleMatch]:
    ranked: list[RoleMatch] = []
    for result in list(results):
        haystack = f"{result.title} {result.snippet}".lower()
        matched_terms = [term for term in ROLE_TERMS if term in haystack]
        score = len(matched_terms)
        if score == 0:
            continue
        ranked.append(
            RoleMatch(
                title=result.title,
                url=result.url,
                source=result.source,
                snippet=result.snippet,
                score=score,
                matched_terms=matched_terms,
            )
        )
    ranked.sort(key=lambda role: (-role.score, role.title.lower()))
    return ranked[:5]


def is_company_role_result(result: SearchResult, contact: Contact) -> bool:
    company = contact.company.strip().lower()
    if not company:
        return False
    haystack = f"{result.title} {result.snippet}".lower()
    if company in haystack:
        return True
    company_domain = _domain_for_search(contact.company_website)
    result_domain = _domain_for_search(result.url)
    return bool(company_domain and result_domain.endswith(company_domain))


def _domain_for_search(url: str) -> str:
    if not url:
        return ""
    parsed = urlparse(url if "://" in url else f"https://{url}")
    return parsed.netloc.replace("www.", "")


def _linkedin_company_jobs_url(company_linkedin: str) -> str:
    if not company_linkedin:
        return ""
    parsed = urlparse(
        company_linkedin if "://" in company_linkedin else f"https://{company_linkedin}"
    )
    if "linkedin.com" not in parsed.netloc:
        return ""
    path = parsed.path.strip("/")
    if not path.startswith("company/"):
        return ""
    company_slug = path.split("/", 2)[1]
    return f"https://www.linkedin.com/company/{company_slug}/jobs/"


def _dedupe_strings(values: list[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for value in values:
        if not value or value in seen:
            continue
        seen.add(value)
        ordered.append(value)
    return ordered
