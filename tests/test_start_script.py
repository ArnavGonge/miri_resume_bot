from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from subprocess import CompletedProcess

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_start_script_setup_creates_local_files_and_syncs(tmp_path: Path) -> None:
    workspace = prepare_script_workspace(tmp_path)
    bin_dir = workspace / "bin"
    log_path = workspace / "commands.log"
    write_fake_command(bin_dir / "uv", log_path)
    write_fake_command(bin_dir / "pdftotext", log_path)

    result = run_start_script(workspace, "1\n", bin_dir)

    assert result.returncode == 0
    assert (workspace / ".env").exists()
    assert (workspace / "credentials").is_dir()
    assert (workspace / "data").is_dir()
    assert "uv sync" in log_path.read_text(encoding="utf-8")
    assert "uv run resume-bot start" not in log_path.read_text(encoding="utf-8")


def test_start_script_run_invokes_guided_bot(tmp_path: Path) -> None:
    workspace = prepare_script_workspace(tmp_path)
    (workspace / ".env").write_text("GEMINI_API_KEY=test-key\n", encoding="utf-8")
    (workspace / "credentials").mkdir()
    (workspace / "credentials" / "gmail_client_secret.json").write_text("{}", encoding="utf-8")
    (workspace / "data").mkdir()
    (workspace / "data" / "Recruiters_Consultants_VICandNSW.xlsx").write_text(
        "placeholder",
        encoding="utf-8",
    )
    (workspace / "data" / "Mridini_Sehgal_CV_General_Preview.pdf").write_text(
        "placeholder",
        encoding="utf-8",
    )
    bin_dir = workspace / "bin"
    log_path = workspace / "commands.log"
    write_fake_command(bin_dir / "uv", log_path)
    write_fake_command(bin_dir / "pdftotext", log_path)

    result = run_start_script(workspace, "2\n", bin_dir)

    assert result.returncode == 0
    assert "uv sync" in log_path.read_text(encoding="utf-8")
    assert "uv run resume-bot start" in log_path.read_text(encoding="utf-8")


def prepare_script_workspace(tmp_path: Path) -> Path:
    workspace = tmp_path / "resume_bot"
    workspace.mkdir()
    shutil.copy(PROJECT_ROOT / "start.sh", workspace / "start.sh")
    shutil.copy(PROJECT_ROOT / ".env.example", workspace / ".env.example")
    os.chmod(workspace / "start.sh", 0o755)
    return workspace


def write_fake_command(path: Path, log_path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"""#!/usr/bin/env bash
echo "$(basename "$0") $*" >> "{log_path}"
exit 0
""",
        encoding="utf-8",
    )
    os.chmod(path, 0o755)


def run_start_script(
    workspace: Path,
    user_input: str,
    bin_dir: Path,
) -> CompletedProcess:
    env = os.environ.copy()
    env["PATH"] = f"{bin_dir}:{env['PATH']}"
    env["HOME"] = str(workspace / "home")
    return subprocess.run(
        [str(workspace / "start.sh")],
        input=user_input,
        text=True,
        cwd=workspace,
        env=env,
        capture_output=True,
        check=False,
    )
