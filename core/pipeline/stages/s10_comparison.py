"""S10 ``comparison`` (CP6): таблица сравнения и выбор лучшего закона."""

from __future__ import annotations

import logging

from pydantic import BaseModel, ConfigDict, Field

from core.domain.control import ControlPoint, FieldSpec
from core.domain.results import StageError, StageResult
from core.domain.session import SessionState
from core.enums import DistributionId, FieldType, SelectionRule, StageId
from core.pipeline.graph import DEPENDENCIES
from core.pipeline.stage import StageSpec

logger = logging.getLogger(__name__)


class S10Params(BaseModel):
    """Параметры CP6: правило выбора и (опционально) ручной выбор закона."""

    model_config = ConfigDict(extra="forbid")

    best: DistributionId | None = Field(
        default=None, description="Выбранный закон (ручной выбор).")
    rule: SelectionRule | None = Field(
        default=None, description="Правило выбора лучшего закона.")
    rationale: str | None = Field(default=None,
                                  description="Обоснование выбора для отчёта.")


def validate(state: SessionState) -> list[StageError]:
    """Проверяет предусловия S10.

    Args:
        state: состояние сессии.

    Returns:
        list[StageError]: пустой список (заготовка).
    """
    return []


def describe_control_point(state: SessionState) -> ControlPoint:
    """Описывает CP6 — выбор лучшего закона.

    Args:
        state: состояние сессии.

    Returns:
        ControlPoint: CP со стадией ``S10``.
    """
    current_rule = state.comparison.rule if state.comparison is not None else SelectionRule.MAX_PVALUE
    selected = state.selected
    return ControlPoint(
        stage_id=StageId.S10,
        title="CP6",
        description=
        "Сравнение законов и выбор лучшего (max p-value, min статистика или вручную).",
        fields=[
            FieldSpec(
                name="rule",
                type=FieldType.ENUM,
                required=False,
                choices=[rule.value for rule in SelectionRule],
                default=current_rule.value,
                description="Правило выбора лучшего закона.",
            ),
            FieldSpec(
                name="best",
                type=FieldType.ENUM,
                required=False,
                choices=[dist.value for dist in DistributionId],
                default=selected.value if selected is not None else None,
                description="Ручной выбор закона.",
            ),
            FieldSpec(
                name="rationale",
                type=FieldType.STRING,
                required=False,
                default=state.rationale,
                description="Обоснование выбора.",
            ),
        ],
        defaults={
            "rule": current_rule.value,
            "rationale": state.rationale,
            **({
                "best": selected.value
            } if selected is not None else {}),
        },
        validators=["выбор согласован с таблицей сравнения"],
        preview_artifacts=["comparison_table"],
        required=state.config.control_points.is_required(StageId.S10),
        allow_skip=state.config.control_points.allow_skip,
    )


def run(state: SessionState, params: S10Params) -> StageResult:
    """Выполняет S10 — построение таблицы сравнения и выбор закона.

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
    stage_id=StageId.S10,
    depends_on=DEPENDENCIES[StageId.S10],
    params_model=S10Params,
    fn=run,
    control_point=describe_control_point,
    validate=validate,
    requires_control_point=True,
)

__all__ = ["SPEC", "S10Params", "describe_control_point", "run", "validate"]
