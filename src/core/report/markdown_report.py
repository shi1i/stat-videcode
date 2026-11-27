"""Markdown-рендеринг отчёта: секции и таблицы без внешних шаблонизаторов."""

from __future__ import annotations

import json
import logging
from typing import Any, Sequence

from core.domain.criteria import ComparisonTable
from core.domain.report import Report

logger = logging.getLogger(__name__)


def _cell(value: Any) -> str:
    """Готовит значение к вставке в ячейку markdown-таблицы.

    Args:
        value: произвольное значение.

    Returns:
        str: текст ячейки без переводов строк и без неэкранированных ``|``.
    """
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "да" if value else "нет"
    if isinstance(value, float):
        return f"{value:.6g}"
    text = str(value).replace("\n", " ").replace("|", "\\|")
    return text.strip() or "—"


def table_md(rows: Sequence[Sequence[Any]], header: Sequence[str]) -> str:
    """Строит markdown-таблицу.

    Args:
        rows: строки данных.
        header: заголовки колонок.

    Returns:
        str: markdown-таблица; при отсутствии строк — сообщение о пустоте.
    """
    if not header:
        return "_таблица пуста_"
    lines = [
        "| " + " | ".join(_cell(item) for item in header) + " |",
        "| " + " | ".join("---" for _ in header) + " |",
    ]
    for row in rows:
        cells = [_cell(item) for item in row]
        if len(cells) < len(header):
            cells.extend("—" for _ in range(len(header) - len(cells)))
        lines.append("| " + " | ".join(cells[:len(header)]) + " |")
    if not rows:
        lines.append("| " + " | ".join("—" for _ in header) + " |")
    return "\n".join(lines)


def render_criteria_table(table: ComparisonTable) -> str:
    """Рендерит таблицу сравнения законов в Markdown.

    Args:
        table: таблица сравнения (S10).

    Returns:
        str: markdown-таблица с законом, p-value, статистикой и решением.
    """
    header = [
        "Закон",
        "Применим",
        "max p-value",
        "min статистика",
        "Решение",
        "Ранг",
        "Предупреждения",
    ]
    rows: list[list[Any]] = []
    for row in table.rows:
        rows.append([
            row.distribution.value,
            row.applicable,
            row.best_p_value,
            row.min_statistic,
            row.decision.value,
            row.rank,
            "; ".join(row.warnings) or "—",
        ])
    body = table_md(rows, header)
    details: list[str] = []
    for row in table.rows:
        for item in row.results:
            if not item.applicable:
                continue
            details.append(
                f"- **{row.distribution.value} / {item.criterion.value}**: "
                f"статистика {item.statistic if item.statistic is not None else '—'}, "
                f"p-value {item.p_value if item.p_value is not None else '—'}, "
                f"решение `{item.decision.value}`")
    parts = [body]
    if details:
        parts.append("\n**Подробности по критериям**\n\n" + "\n".join(details))
    return "\n".join(parts)


def _render_section(report: Report, section_key: str, title: str, data: Any,
                    kind: str) -> str:
    """Рендерит одну секцию отчёта.

    Args:
        report: отчёт-источник.
        section_key: ключ секции.
        title: заголовок секции.
        data: данные секции.
        kind: вид содержимого (``text``/``table``/``json``/``chart``/``file``).

    Returns:
        str: markdown-фрагмент секции.
    """
    if section_key == "criteria" and report.criteria_table is not None:
        return render_criteria_table(report.criteria_table)
    if kind == "table" and isinstance(data, dict):
        header = data.get("header") or []
        rows = data.get("rows") or []
        return table_md(rows, header)
    if kind == "text":
        return str(data) if data not in (None, "") else "_нет данных_"
    if kind in {"json", "chart"}:
        if not data:
            return "_нет данных_"
        return "```json\n" + json.dumps(data, ensure_ascii=False,
                                        indent=2) + "\n```"
    return f"`{data}`" if data is not None else "_нет данных_"


def render_markdown(report: Report) -> str:
    """Рендерит отчёт в Markdown.

    Args:
        report: собранный отчёт.

    Returns:
        str: markdown-документ с секциями исследования.
    """
    lines: list[str] = [f"# {report.title}", ""]
    lines.append(f"- Сессия: `{report.session_id or '—'}`")
    lines.append(f"- Сформирован: {report.generated_at.isoformat()}")
    lines.append(
        f"- Выбранный закон: **{report.selected.value if report.selected is not None else 'не выбран'}**"
    )
    lines.append("")

    for section in report.sections:
        lines.append(f"## {section.title}")
        if section.description:
            lines.append(f"_{section.description}_")
        lines.append("")
        lines.append(
            _render_section(report, section.key, section.title, section.data,
                            section.kind))
        lines.append("")

    if report.warnings:
        lines.append("## Предупреждения")
        lines.append("")
        lines.extend(f"- {warning}" for warning in report.warnings)
        lines.append("")

    logger.debug("render_markdown: секций — %d", len(report.sections))
    return "\n".join(lines).rstrip() + "\n"


__all__ = ["render_criteria_table", "render_markdown", "table_md"]
