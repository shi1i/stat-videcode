from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from core.domain.results import StageError, StageResult
from core.domain.session import SessionState


def stage_messages(result: StageResult) -> list[str]:
    errors = [error.message for error in result.errors]
    warnings = list(result.warnings)
    return [*errors, *warnings]


def collect_messages(state: SessionState) -> tuple[str, ...]:
    messages: list[str] = []
    for result in state.results.values():
        messages.extend(stage_messages(result))
    if state.report:
        report_warnings = state.report.get("warnings", [])
        messages.extend(str(item) for item in report_warnings)
    return tuple(dict.fromkeys(messages))


def config_payload(config_input: Any) -> dict[str, Any]:
    """Convert small UI config form into S0 payload."""
    if config_input is None:
        return {}
    return {
        "title": config_input.title,
        "seed": config_input.seed,
        "yastremsky_theta": config_input.theta,
        "automation": {
            "enabled": True,
            "per_stage": {"S4": False, "S9": False},
        },
        "computation": {
            "binning_rule": config_input.binning_rule.value,
            "max_bins": config_input.max_bins,
        },
    }


def format_exception(exc: BaseException) -> str:
    return f"Не удалось выполнить анализ: {exc}"
