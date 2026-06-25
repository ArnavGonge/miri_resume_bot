# Recruiter Email Bot Design

Date: 2026-06-25

## Goal

Build a functional Python command-line bot that helps send personalized recruiter outreach emails from Gmail. The bot will read recruiter contacts from the provided XLSX file, read the provided resume PDF, look for matching open roles on LinkedIn Jobs and company career pages, draft a short email with Gemini, show transparent status messages, and ask for approval before sending.

The first version prioritizes practical usefulness, low cost, and control over polish.

## Inputs

- Recruiter workbook: `data/Recruiters_Consultants_VICandNSW.xlsx`
- Resume PDF: `data/Mridini_Sehgal_CV_General_Preview.pdf`
- Gemini API key from Google AI Studio
- Gmail OAuth client credentials for the sender account

The workbook already includes useful enrichment fields:

- `first_name`
- `last_name`
- `company`
- `linkedin`
- `company_linkedin`
- `company_website`
- `work_email`
- `location`
- `job_title`
- `expertise`
- `profile_summary`
- `company_domain`
- `company_description`

## User Workflow

The bot processes recruiters one at a time.

For each recruiter, it prints status messages such as:

```text
Processing: Terri Kennie, Arinco
Email: terri.kennie@arinco.com.au
Recruiter LinkedIn: https://www.linkedin.com/in/terri-kennie/
Company website: https://arinco.com.au

Checking local status ledger...
Scanning LinkedIn Jobs...
Scanning company careers page...
Pages scanned:
- https://www.linkedin.com/jobs/search/?keywords=...
- https://arinco.com.au/careers

Roles found:
- Marketing Coordinator - https://...
- Graduate Business Analyst - https://...

Crafting email with Gemini...
```

After drafting, it shows the email body and asks:

```text
[s] send now
[e] edit before sending
[d] save draft only
[k] skip
[q] quit
```

Sending is never automatic in v1. Even when send mode is enabled, each recruiter requires explicit approval.

## Tracking And Partial Runs

The bot must support partial runs. It should be safe to process a few recruiters, stop, and restart later without losing progress or resending to the same person.

SQLite will be the durable local ledger, stored at `data/resume_bot.sqlite3` by default.

Implementation note: the project is `uv`-managed, packaged under `src/resume_bot`, and includes a
Dockerfile so the same CLI can run locally or inside a container later.

The ledger will track:

- stable contact key, derived from `work_email` when present
- source row number
- recruiter name, email, company, LinkedIn URL
- current status: `pending`, `researched`, `drafted`, `sent`, `skipped`, `failed`
- latest draft subject and body
- roles found and role URLs
- pages scanned
- Gemini model used
- Gmail message ID after send
- timestamps for first seen, last researched, drafted, sent, skipped, and failed
- error messages for failed rows

The bot will skip contacts already marked `sent` unless the user passes an explicit retry or force flag. Retry and force commands must print a warning before preparing another email for the same contact.

Useful commands:

```bash
python -m resume_bot status
python -m resume_bot run --limit 5 --dry-run
python -m resume_bot run --limit 10 --send
python -m resume_bot run --only-status pending
python -m resume_bot retry --email someone@example.com
```

The status command should show counts by status and the next few pending contacts. The XLSX file will remain unchanged in v1. Export commands can generate reports later if needed.

## Role Search

The bot should search only:

- LinkedIn Jobs
- company career pages

It should not search broad job boards such as Seek, Indeed, or general aggregator sites in v1.

Target role stream is intentionally broad:

- marketing
- communications
- brand
- CRM
- content
- proposal and bid writing
- analytics and reporting
- business analyst
- project coordinator
- sales or business development support
- consulting support
- graduate and entry-level roles

The search system should be free-first. It may use DuckDuckGo-style public search or lightweight HTML search where available, with delays and caching to reduce throttling. Search failures should not stop the run.

If roles are found, the draft should mention the strongest matching role or career stream. If no suitable role is found, the draft should become a warm speculative outreach and clearly avoid inventing role names.

## Email Drafting

Gemini will draft concise emails using:

- resume summary and relevant highlights
- recruiter fields from the workbook
- company description from the workbook
- recruiter profile summary when available
- matching roles and URLs when found

The email should:

- be short and human
- address the recruiter by first name
- briefly connect the candidate to the company or relevant role
- highlight marketing, communications, analytics, CRM, proposal, and coordination experience where relevant
- mention the attached CV
- ask whether there are suitable opportunities or whether a quick chat is possible

The email should not:

- invent roles, claims, personal connections, or recruiter details
- over-personalize from weak evidence
- sound like a long cover letter
- imply the recruiter has personally posted a role unless that is known

## Gmail Sending

Gmail integration will use OAuth, not a Google password.

The bot will:

- authenticate once through a local OAuth flow
- store the Gmail token locally under `credentials/`
- create MIME emails with the resume PDF attached
- send only after approval
- store the Gmail message ID in SQLite after a successful send

Required environment or config values:

```text
GEMINI_API_KEY=...
GMAIL_CREDENTIALS_PATH=credentials/gmail_client_secret.json
```

## Configuration

The first version should provide conservative defaults:

```text
--input data/Recruiters_Consultants_VICandNSW.xlsx
--resume data/Mridini_Sehgal_CV_General_Preview.pdf
--db data/resume_bot.sqlite3
--limit 5
--dry-run
--delay 3
```

The user can increase the limit after confirming the flow works.

## Architecture

Proposed package layout:

```text
resume_bot/
  __init__.py
  cli.py
  config.py
  contacts.py
  resume.py
  search.py
  roles.py
  gemini.py
  gmail.py
  cache.py
  models.py
```

Module responsibilities:

- `cli.py`: command routing, terminal status messages, approval prompts
- `config.py`: environment variables, paths, defaults
- `contacts.py`: XLSX parsing and row normalization
- `resume.py`: PDF text extraction through local `pdftotext`
- `search.py`: free-first web search abstraction
- `roles.py`: role query generation, role filtering, result ranking
- `gemini.py`: Gemini prompt construction and response parsing
- `gmail.py`: Gmail OAuth, MIME creation, attachment handling, send
- `cache.py`: SQLite schema and status ledger operations
- `models.py`: shared dataclasses for contacts, roles, drafts, and statuses

## Error Handling

The bot should continue to the next recruiter when possible.

Expected failure handling:

- missing email: mark `failed` or `skipped`, do not draft
- missing company website: search LinkedIn Jobs and use workbook company fields
- search blocked or empty: draft speculative email
- Gemini error or rate limit: mark `failed`, store error, continue or pause depending on error
- Gmail auth error: stop sending and explain required setup
- Gmail send error: mark `failed`, store error, do not mark as sent

## Testing

Focused tests should cover:

- contact parsing from the provided workbook shape
- resume text extraction fallback behavior
- SQLite status transitions
- role filtering and ranking with sample search results
- email approval flow without actually sending
- Gmail MIME construction with the PDF attached

External services should be mocked in tests. A manual smoke test should run with `--limit 1 --dry-run` before any real sending.

## Out Of Scope For V1

- pretty UI
- automated bulk sending without approval
- LinkedIn login or private LinkedIn scraping
- broad job-board scraping
- editing the source XLSX in place
- perfect search reliability
- CRM-style campaign analytics
