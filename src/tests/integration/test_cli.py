"""CLI: команды run / report / state исполняются end-to-end."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from core.cli import main


def test_cli_run_then_report_then_state(
    tmp_path: Path,
    tmp_config_file: Path,
    tmp_data_file: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Последовательность run → report → state возвращает 0 и пишет сессию."""
    session_path = tmp_path / "session.json"

    code = main([
        "run",
        "--config",
        str(tmp_config_file),
        "--data",
        str(tmp_data_file),
        "--until",
        "S4",
        "--auto",
        "--session",
        str(session_path),
    ])
    captured = capsys.readouterr()
    assert code == 0
    assert session_path.exists()
    summary = json.loads(captured.out)
    assert summary["until"] == "S4"
    assert summary["results"]

    report_path = tmp_path / "report.md"
    assert (main([
        "report",
        "--session",
        str(session_path),
        "--out",
        str(report_path),
        "--fmt",
        "md",
    ]) == 0)
    capsys.readouterr()
    assert report_path.exists()
    assert len(report_path.read_text(encoding="utf-8")) > 0

    assert main(["state", "--session", str(session_path)]) == 0
    state_payload = json.loads(capsys.readouterr().out)
    assert state_payload["schema_version"] == 1
    assert state_payload["results"]["S4"]["status"] == "done"


def test_cli_run_without_session_flag(
    tmp_config_file: Path,
    tmp_data_file: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Без --session команда run всё равно отрабатывает и печатает сводку."""
    code = main([
        "run",
        "--config",
        str(tmp_config_file),
        "--data",
        str(tmp_data_file),
        "--until",
        "S3",
        "--auto",
    ])
    captured = capsys.readouterr()
    assert code == 0
    summary = json.loads(captured.out)
    assert summary["session"] is None
