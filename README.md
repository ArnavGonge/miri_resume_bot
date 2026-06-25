# Resume Bot

`resume-bot` is a small Python CLI for recruiter outreach. It reads a recruiter workbook,
extracts your resume text from PDF, researches LinkedIn and company career pages, drafts a
custom email with Gemini, and asks for approval before sending via Gmail with your PDF attached.

## Features

- Reads recruiter rows from `data/Recruiters_Consultants_VICandNSW.xlsx`
- Extracts resume text from `data/Mridini_Sehgal_CV_General_Preview.pdf`
- Searches LinkedIn profiles, LinkedIn jobs, and company career pages
- Filters roles against a broad marketing, brand, CRM, content, analytics, and operations stream
- Tracks progress in SQLite so runs can resume in batches
- Shows transparent terminal status updates for each recruiter
- Supports dry-run drafts and approval-gated Gmail sending with resume attachment

## Requirements

- Python 3.12
- `uv`
- `pdftotext` from Poppler
- Google AI Studio API key for Gemini
- Google OAuth client credentials for Gmail API send access

## Setup

For a non-technical handoff on macOS, the intended flow is:

```bash
git clone <repo-url>
cd resume_bot
chmod +x start.sh
./start.sh
```

Choose option `1` for setup the first time. The script installs/checks local dependencies,
creates `.env` from `.env.example`, creates `credentials/` and `data/`, and tells you which
private files still need to be added.

The script can install/check `uv`, Python dependencies, and Poppler when Homebrew is
available. It cannot create private credentials for you, so you still need to add:

- `GEMINI_API_KEY` in `.env`
- Gmail OAuth credentials at `credentials/gmail_client_secret.json`
- the recruiter workbook at `data/Recruiters_Consultants_VICandNSW.xlsx`
- the resume PDF at `data/Mridini_Sehgal_CV_General_Preview.pdf`

After setup, run `./start.sh` again and choose option `2` to run or resume the bot.

### Manual setup

1. Install dependencies manually:

```bash
UV_CACHE_DIR=/tmp/uv-cache uv sync
```

2. Copy environment variables into `.env` or export them in your shell:

```text
GEMINI_API_KEY=...
GMAIL_CREDENTIALS_PATH=credentials/gmail_client_secret.json
GMAIL_TOKEN_PATH=credentials/gmail_token.json
```

3. Place Gmail OAuth client credentials at the path set by `GMAIL_CREDENTIALS_PATH`.

4. Ensure `pdftotext` is installed:

```bash
pdftotext -v
```

## Usage

### Friend-friendly guided mode

On macOS, open Terminal in this folder and run:

```bash
./start.sh
```

Choose option `1` to setup or repair the installation. Choose option `2` to run or resume
the bot after setup.

The guided flow lets you:

- continue from the next unfinished recruiter
- start from an Excel row number
- find someone by name, email, or company
- choose draft-only, test-send, or real-send mode
- pause safely by pressing `q` at the recruiter approval prompt

Progress is saved after each recruiter in `data/resume_bot.sqlite3` and mirrored back into
the workbook. The workbook gets `resume_bot_*` status columns, and processed rows are color
coded: green for sent, blue for test sent, yellow for drafted/researched, red for failed,
grey for skipped, and dark grey for denied.

You can also run the guided mode directly:

```bash
UV_CACHE_DIR=/tmp/uv-cache uv run resume-bot start
```

### Advanced commands

Show batch status:

```bash
UV_CACHE_DIR=/tmp/uv-cache uv run resume-bot status
```

Process the next five recruiters in dry-run mode:

```bash
UV_CACHE_DIR=/tmp/uv-cache uv run resume-bot run --limit 5
```

Process and allow sending:

```bash
UV_CACHE_DIR=/tmp/uv-cache uv run resume-bot run --limit 3 --send
```

Retry a specific recruiter:

```bash
UV_CACHE_DIR=/tmp/uv-cache uv run resume-bot retry --email recruiter@example.com
```

## Approval Flow

For each recruiter the CLI prints:

- Recruiter name, company, email
- Recruiter LinkedIn URL
- Pages scanned
- Matching roles found
- Draft subject and email body

Then it prompts for:

- `s`: send now
- `e`: edit the draft in terminal
- `d`: deny sending but keep draft
- `k`: skip for now
- `q`: quit the run

## Docker

Build:

```bash
docker build -t resume-bot .
```

Run status:

```bash
docker run --rm \
  -v "$PWD/data:/app/data" \
  -v "$PWD/credentials:/app/credentials" \
  --env-file .env \
  resume-bot status
```
