"""S5 ``parameter_estimation`` (CP5): подгонка параметров через ``scipy.stats.fit``."""

from __future__ import annotations

import logging

from pydantic import BaseModel, ConfigDict, Field

from core.domain.control import ControlPoint, FieldSpec
from core.domain.results import StageError, StageResult
from core.domain.session import SessionState
from core.enums import CriterionId, FieldType, StageId, TailMerging
from core.pipeline.graph import DEPENDENCIES
from core.pipeline.stage import StageSpec

logger = logging.getLogger(__name__)


class S59Params(BaseModel):
    """Общая база параметров CP5 для S5 (подгонка) и S9 (критерии)."""

    model_config = ConfigDict(extra="forbid")

    criteria: list[CriterionId] | None = Field(
        default=None, description="Запрошенные критерии согласия.")
    alpha: float | None = Field(default=None,
                                gt=0,
                                lt=1,
                                description="Уровень значимости α.")
    min_expected: int | None = Field(
        default=None, ge=1, description="Порог объединения редких интервалов.")
    yastremsky_theta: float | None = Field(
        default=None, gt=0, description="θ критерия Ястремского.")
    max_bins: int | None = Field(
        default=None,
        ge=2,
        le=200,
        description="Верхняя граница числа интервалов.")
    merge_rule: TailMerging | None = Field(
        default=None, description="Правило объединения редких интервалов.")


class S5Params(S59Params):
    """Параметры CP5 для S5: те же поля, что у S9 (совместная точка)."""


def validate(state: SessionState) -> list[StageError]:
    """Проверяет предусловия S5.

    Args:
        state: состояние сессии.

    Returns:
        list[StageError]: пустой список (заготовка).
    """
    return []


def describe_control_point(state: SessionState) -> ControlPoint:
    """Описывает CP5 — настройки критериев и объединения интервалов.

    Args:
        state: состояние сессии.

    Returns:
        ControlPoint: CP со стадией ``S5`` (совместно с S9).
    """
    computation = state.config.computation
    settings = state.criteria_settings
    criteria = settings.criteria if settings is not None else [
        CriterionId.PEARSON
    ]
    alpha = settings.alpha if settings is not None else computation.alpha
    min_expected = settings.min_expected if settings is not None else max(
        int(computation.min_expected), 1)
    theta = (settings.yastremsky_theta if settings is not None else
             (computation.yastremsky_theta or state.config.yastremsky_theta))
    return ControlPoint(
        stage_id=StageId.S5,
        title="CP5",
        description=
        "Выбор критериев, α, порога объединения редких интервалов и θ (общая с S9).",
        fields=[
            FieldSpec(
                name="criteria",
                type=FieldType.MULTI_ENUM,
                required=False,
                choices=[criterion.value for criterion in CriterionId],
                default=[criterion.value for criterion in criteria],
                multiple=True,
                description="Критерии согласия.",
            ),
            FieldSpec(
                name="alpha",
                type=FieldType.FLOAT,
                required=False,
                default=alpha,
                range=(0.001, 0.999),
                description="Уровень значимости α.",
            ),
            FieldSpec(
                name="min_expected",
                type=FieldType.INTEGER,
                required=False,
                default=min_expected,
                range=(1.0, 100.0),
                description="Порог объединения редких интервалов.",
            ),
            FieldSpec(
                name="yastremsky_theta",
                type=FieldType.FLOAT,
                required=False,
                default=theta,
                range=(0.001, 10.0),
                description="θ критерия Ястремского.",
            ),
        ],
        defaults={
            "criteria": [criterion.value for criterion in criteria],
            "alpha": alpha,
            "min_expected": min_expected,
            "yastremsky_theta": theta,
        },
        validators=[
            "criteria non_empty", "0 < alpha < 1", "min_expected >= 1",
            "theta > 0"
        ],
        preview_artifacts=["estimates_table", "fit_warnings"],
        required=state.config.control_points.is_required(StageId.S5),
        allow_skip=state.config.control_points.allow_skip,
    )


def run(state: SessionState, params: S5Params) -> StageResult:
    """Выполняет S5 — подгонка параметров отобранных законов.

    Args:
        state: состояние сессии.
        params: параметры CP5.

    Returns:
        StageResult: результат стадии.

    Raises:
        NotImplementedError: тело реализуется в шаге 3c.
    """
    raise NotImplementedError("TODO(3c)")


SPEC = StageSpec(
    stage_id=StageId.S5,
    depends_on=DEPENDENCIES[StageId.S5],
    params_model=S5Params,
    fn=run,
    control_point=describe_control_point,
    validate=validate,
    requires_control_point=True,
)

__all__ = [
    "SPEC", "S59Params", "S5Params", "describe_control_point", "run",
    "validate"
]
