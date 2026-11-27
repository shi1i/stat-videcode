"""Экспорт отчёта в JSON и Markdown после полного прогона."""

from __future__ import annotations

import json
from pathlib import Path

from core.pipeline.session import Session


def test_export_markdown_report(completed_session: Session,
                                tmp_path: Path) -> None:
    """Markdown-отчёт непустой и содержит ключевые секции."""
    target = tmp_path / "report.md"

    written = completed_session.export_report(target, fmt="md")

    assert written == target
    text = target.read_text(encoding="utf-8")
    assert len(text) > 0
    for section in ("## Контекст", "## Данные", "## Критерии согласия",
                    "## Выбранный закон"):
        assert section in text


def test_export_json_report(completed_session: Session,
                            tmp_path: Path) -> None:
    """JSON-отчёт валиден и содержит выбранный закон."""
    target = tmp_path / "report.json"

    written = completed_session.export_report(target, fmt="json")

    assert written == target
    payload = json.loads(target.read_text(encoding="utf-8"))
    assert payload["selected"] is not None
    assert payload["sections"]
    assert any(section["key"] == "criteria" for section in payload["sections"])
