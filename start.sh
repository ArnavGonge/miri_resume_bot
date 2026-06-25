#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

WORKBOOK_PATH="data/Recruiters_Consultants_VICandNSW.xlsx"
RESUME_PATH="data/Mridini_Sehgal_CV_General_Preview.pdf"
GMAIL_CREDENTIALS_PATH="credentials/gmail_client_secret.json"

main() {
  print_header
  echo "1. Setup or repair installation"
  echo "2. Run or resume the bot"
  echo "3. Quit"
  printf "Choose 1-3: "
  read -r choice

  case "${choice:-2}" in
    1)
      setup_project
      ;;
    2)
      run_project
      ;;
    3|q|Q)
      echo "No changes made."
      ;;
    *)
      echo "I did not understand that choice."
      exit 1
      ;;
  esac
}

print_header() {
  echo ""
  echo "Resume Bot"
  echo "=========="
  echo ""
}

setup_project() {
  ensure_uv
  ensure_project_folders
  ensure_env_file
  ensure_poppler
  sync_project
  echo ""
  echo "Setup check"
  if check_required_files; then
    echo "Setup looks ready. Run ./start.sh again and choose option 2."
  else
    echo ""
    echo "Setup created the local folders it can manage."
    echo "Add the missing items above, then run ./start.sh again and choose option 2."
  fi
}

run_project() {
  ensure_uv
  ensure_poppler
  sync_project
  echo ""
  if ! check_required_files; then
    echo ""
    echo "Fix the missing items above, or run ./start.sh and choose option 1 for setup help."
    exit 1
  fi
  uv run resume-bot start
}

ensure_uv() {
  if command -v uv >/dev/null 2>&1; then
    return
  fi

  echo "uv is not installed. Installing uv..."
  if ! command -v curl >/dev/null 2>&1; then
    echo "curl is required to install uv. Install curl, then run this script again."
    exit 1
  fi

  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$PATH"

  if ! command -v uv >/dev/null 2>&1; then
    echo "uv installed, but it is not available in this shell yet."
    echo "Close and reopen Terminal, then run ./start.sh again."
    exit 1
  fi
}

ensure_project_folders() {
  mkdir -p credentials data
}

ensure_env_file() {
  if [ -f ".env" ]; then
    return
  fi

  if [ -f ".env.example" ]; then
    cp ".env.example" ".env"
    echo "Created .env from .env.example."
    return
  fi

  cat > ".env" <<'ENV'
GEMINI_API_KEY=replace-with-google-ai-studio-key
GMAIL_CREDENTIALS_PATH=credentials/gmail_client_secret.json
GMAIL_TOKEN_PATH=credentials/gmail_token.json
ENV
  echo "Created .env."
}

ensure_poppler() {
  if command -v pdftotext >/dev/null 2>&1; then
    return
  fi

  echo "pdftotext is not installed. It comes from Poppler."
  if command -v brew >/dev/null 2>&1; then
    echo "Installing Poppler with Homebrew..."
    brew install poppler
    return
  fi

  echo "Homebrew is not installed, so this script cannot install Poppler automatically."
  echo "Install Homebrew from https://brew.sh, then run: brew install poppler"
  exit 1
}

sync_project() {
  echo "Installing Python dependencies..."
  uv sync
}

check_required_files() {
  local ready=0
  local gemini_key=""

  if [ ! -f ".env" ]; then
    echo "- Missing .env. Choose option 1 to create it."
    ready=1
  else
    set -a
    # shellcheck disable=SC1091
    . "./.env"
    set +a
    gemini_key="${GEMINI_API_KEY:-}"
  fi

  if [ -z "$gemini_key" ] || [ "$gemini_key" = "replace-with-google-ai-studio-key" ]; then
    echo "- Add your Gemini API key to .env as GEMINI_API_KEY=..."
    ready=1
  fi

  if [ ! -f "$GMAIL_CREDENTIALS_PATH" ]; then
    echo "- Add Gmail OAuth credentials at $GMAIL_CREDENTIALS_PATH"
    ready=1
  fi

  if [ ! -f "$WORKBOOK_PATH" ]; then
    echo "- Add the recruiter workbook at $WORKBOOK_PATH"
    ready=1
  fi

  if [ ! -f "$RESUME_PATH" ]; then
    echo "- Add the resume PDF at $RESUME_PATH"
    ready=1
  fi

  return "$ready"
}

main "$@"
