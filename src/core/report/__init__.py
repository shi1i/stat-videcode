"""Слой отчётов: сборка, JSON- и Markdown-рендеринг, экспорт."""

from __future__ import annotations

import logging
from pathlib import Path

from core.domain.report import Report
from core.domain.session import SessionState
from core.enums import ReportFormat
from core.errors import ReportExportError
from core.report.builder import build_report
from core.report.json_report import render_json
from core.report.markdown_report import (
    render_criteria_table,
    render_markdown,
    table_md,
)

logger = logging.getLogger(__name__)


def export(
    state: SessionState,
    path: str | Path,
    fmt: ReportFormat | str = "json",
) -> Path:
    """Экспортирует отчёт сессии в файл.

    Args:
        state: состояние сессии.
        path: путь назначения.
        fmt: формат отчёта (``"json"`` или ``"md"``, либо ``ReportFormat``).

    Returns:
        Path: путь записанного файла.

    Raises:
        ReportExportError: если формат не поддерживается или файл не записан.
    """
    try:
        report_format = fmt if isinstance(fmt, ReportFormat) else ReportFormat(
            str(fmt).lower())
    except ValueError as exc:
        raise ReportExportError(
            f"неподдерживаемый формат отчёта: {fmt!r} (ожидалось 'json' или 'md')"
        ) from exc

    report: Report = build_report(state)
    content = render_json(
        report) if report_format is ReportFormat.JSON else render_markdown(
            report)

    target = Path(path)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    except OSError as exc:
        raise ReportExportError(
            f"не удалось записать отчёт в {target}: {exc}") from exc

    logger.info("отчёт (%s) записан: %s", report_format.value, target)
    return target


__all__ = [
    "Report",
    "build_report",
    "export",
    "render_criteria_table",
    "render_json",
    "render_markdown",
    "table_md",
]
