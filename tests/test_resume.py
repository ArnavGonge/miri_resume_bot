import subprocess
from pathlib import Path

import pytest

from resume_bot.resume import extract_resume_text


def test_extract_resume_text_success(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    pdf_path = tmp_path / "resume.pdf"
    pdf_path.write_bytes(b"%PDF-1.4 test")

    def fake_run(*args, **kwargs):
        return subprocess.CompletedProcess(
            args=args[0], returncode=0, stdout="Resume text", stderr=""
        )

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert extract_resume_text(pdf_path) == "Resume text"


def test_extract_resume_text_failure(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    pdf_path = tmp_path / "resume.pdf"
    pdf_path.write_bytes(b"%PDF-1.4 test")

    def fake_run(*args, **kwargs):
        return subprocess.CompletedProcess(
            args=args[0], returncode=1, stdout="", stderr="missing poppler"
        )

    monkeypatch.setattr(subprocess, "run", fake_run)
    with pytest.raises(RuntimeError, match="missing poppler"):
        extract_resume_text(pdf_path)
