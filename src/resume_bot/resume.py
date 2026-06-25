from __future__ import annotations

import subprocess
from pathlib import Path


def extract_resume_text(pdf_path: str | Path) -> str:
    path = Path(pdf_path)
    completed = subprocess.run(
        ["pdftotext", str(path), "-"],
        check=False,
        capture_output=True,
        text=True,
    )
    if completed.returncode != 0:
        stderr = completed.stderr.strip() or "unknown pdftotext error"
        raise RuntimeError(f"Failed to extract resume text from {path}: {stderr}")
    text = completed.stdout.strip()
    if not text:
        raise RuntimeError(f"No text extracted from {path}")
    return text
