"""S4 ``hypothesis`` (CP4): фиксированный перечень законов и ручной выбор."""

from __future__ import annotations

import logging
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from core.domain.control import ControlPoint, FieldSpec
from core.domain.results import StageError, StageResult
from core.domain.session import SessionState
from core.enums import DistributionId, FieldType, StageId
from core.pipeline.graph import DEPENDENCIES
from core.pipeline.stage import StageSpec

logger = logging.getLogger(__name__)


class S4Params(BaseModel):
    """Параметры CP4: отобранные законы и способ отбора."""

    model_config = ConfigDict(extra="forbid")

    families: list[DistributionId] | None = Field(
        default=None, description="Законы, отобранные для оценки параметров.")
    mode: Literal["auto", "manual", "hybrid"] | None = Field(
        default=None, description="Способ отбора кандидатов.")

    @field_validator("families")
    @classmethod
    def _check_unique(
            cls,
            value: list[DistributionId] | None) -> list[DistributionId] | None:
        """Проверяет отсутствие дубликатов в отобранных законах.

        Args:
            value: список законов.

        Returns:
            list[DistributionId] | None: исходный список.

        Raises:
            ValueError: при дубликатах.
        """
        if value is not None and len(set(value)) != len(value):
            raise ValueError("families содержит дубликаты")
        return value


def validate(state: SessionState) -> list[StageError]:
    """Проверяет предусловия S4.

    Args:
        state: состояние сессии.

    Returns:
        list[StageError]: пустой список (заготовка).
    """
    return []


def describe_control_point(state: SessionState) -> ControlPoint:
    """Описывает CP4 — выбор семейств распределения.

    Args:
        state: состояние сессии.

    Returns:
        ControlPoint: CP со стадией ``S4``.
    """
    selected = state.hypothesis.selected if state.hypothesis is not None else []
    return ControlPoint(
        stage_id=StageId.S4,
        title="CP4",
        description=
        "Выбор законов-кандидатов: автоотбор по эвристикам или вручную.",
        fields=[
            FieldSpec(
                name="families",
                type=FieldType.MULTI_ENUM,
                required=False,
                choices=[dist.value for dist in DistributionId],
                default=[dist.value for dist in selected],
                multiple=True,
                description="Законы для оценки параметров.",
            ),
            FieldSpec(
                name="mode",
                type=FieldType.ENUM,
                required=False,
                choices=["auto", "manual", "hybrid"],
                default=state.hypothesis.mode
                if state.hypothesis is not None else "auto",
                description="Способ отбора кандидатов.",
            ),
        ],
        defaults={
            "families": [dist.value for dist in selected],
            "mode":
            state.hypothesis.mode if state.hypothesis is not None else "auto",
        },
        validators=["families non_empty", "fisher допустим только с warning"],
        preview_artifacts=["heuristics_table"],
        required=state.config.control_points.is_required(StageId.S4),
        allow_skip=state.config.control_points.allow_skip,
    )


def run(state: SessionState, params: S4Params) -> StageResult:
    """Выполняет S4 — формирование списка кандидатов.

    Args:
        state: состояние сессии.
        params: параметры CP4.

    Returns:
        StageResult: результат стадии.

    Raises:
        NotImplementedError: тело реализуется в шаге 3c.
    """
    raise NotImplementedError("TODO(3c)")


SPEC = StageSpec(
    stage_id=StageId.S4,
    depends_on=DEPENDENCIES[StageId.S4],
    params_model=S4Params,
    fn=run,
    control_point=describe_control_point,
    validate=validate,
    requires_control_point=True,
)

__all__ = ["SPEC", "S4Params", "describe_control_point", "run", "validate"]
