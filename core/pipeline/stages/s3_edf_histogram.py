"""S3 ``edf_histogram`` (CP3): ЭФР, гистограмма, настройки разбиения."""

from __future__ import annotations

import logging

from pydantic import BaseModel, ConfigDict, Field

from core.domain.control import ControlPoint, FieldSpec
from core.domain.results import StageError, StageResult
from core.domain.session import SessionState
from core.domain.variation import BinningSpec
from core.enums import BinningRule, FieldType, StageId
from core.pipeline.graph import DEPENDENCIES
from core.pipeline.stage import StageSpec

logger = logging.getLogger(__name__)


class S3Params(BaseModel):
    """Параметры CP3: правило разбиения и масштаб отображения."""

    model_config = ConfigDict(extra="forbid")

    binning: BinningSpec | None = Field(
        default=None, description="Настройки разбиения на интервалы.")
    rule: BinningRule | None = Field(
        default=None, description="Правило разбиения (краткая форма).")
    scale: str | None = Field(default=None,
                              description="Масштаб графиков: linear/log.")


def validate(state: SessionState) -> list[StageError]:
    """Проверяет предусловия S3.

    Args:
        state: состояние сессии.

    Returns:
        list[StageError]: пустой список (заготовка).
    """
    return []


def describe_control_point(state: SessionState) -> ControlPoint:
    """Описывает CP3 — просмотр ЭФР/гистограммы и настройка разбиения.

    Args:
        state: состояние сессии.

    Returns:
        ControlPoint: CP со стадией ``S3``.
    """
    default_rule = (state.histogram.rule if state.histogram is not None else
                    state.config.computation.binning_rule)
    return ControlPoint(
        stage_id=StageId.S3,
        title="CP3",
        description=
        "Просмотр ЭФР и гистограммы, настройка разбиения и перезапуск S3.",
        fields=[
            FieldSpec(
                name="binning.rule",
                type=FieldType.ENUM,
                required=False,
                choices=[rule.value for rule in BinningRule],
                default=default_rule.value,
                description="Правило разбиения на интервалы.",
            ),
            FieldSpec(
                name="max_bins",
                type=FieldType.INTEGER,
                required=False,
                default=state.config.computation.max_bins,
                range=(2.0, 200.0),
                description="Верхняя граница числа интервалов.",
            ),
            FieldSpec(
                name="scale",
                type=FieldType.ENUM,
                required=False,
                choices=["linear", "log"],
                default="linear",
                description="Масштаб графиков.",
            ),
        ],
        defaults={
            "binning.rule": default_rule.value,
            "max_bins": state.config.computation.max_bins,
            "scale": "linear",
        },
        validators=["max_bins in [2, 200]"],
        preview_artifacts=["edf", "histogram"],
        required=state.config.control_points.is_required(StageId.S3),
        allow_skip=state.config.control_points.allow_skip,
    )


def run(state: SessionState, params: S3Params) -> StageResult:
    """Выполняет S3 — построение ЭФР и гистограммы.

    Args:
        state: состояние сессии.
        params: параметры CP3.

    Returns:
        StageResult: результат стадии.

    Raises:
        NotImplementedError: тело реализуется в шаге 3c.
    """
    raise NotImplementedError("TODO(3c)")


SPEC = StageSpec(
    stage_id=StageId.S3,
    depends_on=DEPENDENCIES[StageId.S3],
    params_model=S3Params,
    fn=run,
    control_point=describe_control_point,
    validate=validate,
    requires_control_point=True,
)

__all__ = ["SPEC", "S3Params", "describe_control_point", "run", "validate"]
