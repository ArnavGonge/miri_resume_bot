from __future__ import annotations

import json

from google import genai

from resume_bot.models import Contact, DraftEmail, ResearchResult


class GeminiDraftClient:
    def __init__(self, api_key: str, model: str = "gemini-2.5-flash") -> None:
        self.client = genai.Client(api_key=api_key)
        self.model = model

    def generate_draft(
        self, contact: Contact, research: ResearchResult, resume_text: str
    ) -> DraftEmail:
        prompt = build_prompt(contact, research, resume_text)
        response = self.client.models.generate_content(model=self.model, contents=prompt)
        text = getattr(response, "text", "") or ""
        return parse_draft_response(text)


def build_prompt(contact: Contact, research: ResearchResult, resume_text: str) -> str:
    roles = "\n".join(
        f"- {role.title} | {role.url} | matched: {', '.join(role.matched_terms)}"
        for role in research.roles_found
    )
    if not roles:
        roles = (
            "- No matching live roles found. Draft a short networking note with no "
            "invented openings."
        )
    pages = "\n".join(f"- {page}" for page in research.pages_scanned) or "- None"
    return f"""
You are drafting a concise outreach email from a job seeker to a recruiter.

Return valid JSON only with this shape:
{{"subject": "...", "body": "..."}}

Rules:
- 80 to 140 words in the email body.
- Professional, warm, and specific.
- Use the recruiter's first name if available.
- Mention the company and the candidate's relevant experience.
- If relevant roles are listed, mention one or two role titles naturally.
- Only mention roles suitable for entry-level to 1-2 levels above entry.
- Do not mention senior, manager, lead, head, director, or executive-leadership roles.
- Do not invent personal facts beyond the supplied context.
- Do not use markdown.

Recruiter:
- Name: {contact.full_name}
- Company: {contact.company}
- Job title: {contact.job_title}
- LinkedIn: {contact.linkedin}
- Profile summary: {contact.profile_summary}

Company:
- Website: {contact.company_website}
- LinkedIn: {contact.company_linkedin}
- Description: {contact.company_description}

Pages scanned:
{pages}

Relevant roles:
{roles}

Candidate resume:
{resume_text[:9000]}
""".strip()


def parse_draft_response(text: str) -> DraftEmail:
    stripped = text.strip()
    if not stripped:
        raise RuntimeError("Gemini returned an empty draft response.")
    try:
        payload = json.loads(stripped)
        subject = str(payload["subject"]).strip()
        body = str(payload["body"]).strip()
    except (KeyError, TypeError, json.JSONDecodeError) as err:
        lines = [line.strip() for line in stripped.splitlines() if line.strip()]
        if not lines:
            raise RuntimeError("Gemini draft response could not be parsed.") from err
        if lines[0].lower().startswith("subject:"):
            subject = lines[0].split(":", 1)[1].strip()
            body = "\n".join(lines[1:]).strip()
        else:
            subject = "Quick introduction"
            body = stripped
    if not subject or not body:
        raise RuntimeError("Gemini draft response is missing subject or body.")
    return DraftEmail(subject=subject, body=body)
