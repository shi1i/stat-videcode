"""JSON-рендеринг отчёта."""

from __future__ import annotations

import logging

from core.domain.report import Report

logger = logging.getLogger(__name__)


def render_json(report: Report, *, indent: int = 2) -> str:
    """Сериализует отчёт в JSON.

    Args:
        report: собранный отчёт.
        indent: отступ форматирования (0 — компактный JSON).

    Returns:
        str: JSON-представление отчёта.
    """
    payload = report.model_dump_json(
        indent=indent) if indent else report.model_dump_json()
    logger.debug("render_json: %d байт", len(payload))
    return payload


__all__ = ["render_json"]
