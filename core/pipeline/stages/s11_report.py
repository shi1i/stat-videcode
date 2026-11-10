"""S11 ``report`` (CP6): построение и экспорт отчёта."""

from __future__ import annotations

import logging

from pydantic import BaseModel, ConfigDict, Field

from core.domain.control import ControlPoint
from core.domain.results import StageError, StageResult
from core.domain.session import SessionState
from core.enums import FieldType, ReportFormat, StageId
from core.pipeline.graph import DEPENDENCIES
from core.pipeline.stage import StageSpec
from core.pipeline.stages.s10_comparison import describe_control_point as _describe_cp6

logger = logging.getLogger(__name__)


class S11Params(BaseModel):
    """Параметры CP6 для отчёта: форматы, путь экспорта, заголовок."""

    model_config = ConfigDict(extra="forbid")

    formats: list[ReportFormat] | None = Field(
        default=None, description="Форматы экспорта отчёта.")
    output_path: str | None = Field(default=None,
                                    description="Путь экспорта отчёта.")
    include_artifacts: bool = Field(
        default=True, description="Включать ли таблицы/графики в отчёт.")


def validate(state: SessionState) -> list[StageError]:
    """Проверяет предусловия S11.

    Args:
        state: состояние сессии.

    Returns:
        list[StageError]: пустой список (заготовка).
    """
    return []


def describe_control_point(state: SessionState) -> ControlPoint:
    """Описывает CP6 для стадии S11 (та же CP, что и у S10).

    Args:
        state: состояние сессии.

    Returns:
        ControlPoint: CP с ``stage_id=S11`` и полями экспорта.
    """
    base = _describe_cp6(state).model_copy(update={"stage_id": StageId.S11})
    return base.model_copy(
        update={
            "title":
            "CP6",
            "description":
            "Экспорт отчёта: форматы, путь, включение артефактов.",
            "fields": [
                *base.fields,
                {
                    "name": "include_artifacts",
                    "type": FieldType.BOOLEAN,
                    "required": False,
                    "default": True,
                    "description": "Включать ли артефакты в отчёт.",
                },
            ],
            "defaults": {
                **base.defaults, "include_artifacts": True
            },
        })


def run(state: SessionState, params: S11Params) -> StageResult:
    """Выполняет S11 — сборку и экспорт отчёта.

    Args:
        state: состояние сессии.
        params: параметры CP6.

    Returns:
        StageResult: результат стадии.

    Raises:
        NotImplementedError: тело реализуется в шаге 3c.
    """
    raise NotImplementedError("TODO(3c)")


SPEC = StageSpec(
    stage_id=StageId.S11,
    depends_on=DEPENDENCIES[StageId.S11],
    params_model=S11Params,
    fn=run,
    control_point=describe_control_point,
    validate=validate,
    requires_control_point=True,
)

__all__ = ["SPEC", "S11Params", "describe_control_point", "run", "validate"]
