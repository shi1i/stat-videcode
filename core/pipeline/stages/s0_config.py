"""S0 ``config`` (CP1): редактирование конфигурации сессии."""

from __future__ import annotations

import logging

from pydantic import BaseModel, ConfigDict, Field

from core.domain.config import (
    AutomationConfig,
    ComputationConfig,
    ControlPointConfig,
    VisualizationConfig,
)
from core.domain.control import ControlPoint, FieldSpec
from core.domain.results import StageError, StageResult
from core.domain.session import SessionState
from core.enums import FieldType, StageId
from core.pipeline.graph import DEPENDENCIES
from core.pipeline.stage import StageSpec

logger = logging.getLogger(__name__)


class S0Params(BaseModel):
    """Параметры CP1: флаги автоматизации/визуализации, θ и seed."""

    model_config = ConfigDict(extra="forbid")

    automation: AutomationConfig | None = Field(
        default=None, description="Флаги автоматизации.")
    visualization: VisualizationConfig | None = Field(
        default=None, description="Флаги визуализации.")
    control_points: ControlPointConfig | None = Field(
        default=None, description="Политика обязательности CP.")
    computation: ComputationConfig | None = Field(
        default=None, description="Настройки расчётов.")
    yastremsky_theta: float | None = Field(
        default=None, gt=0, description="θ критерия Ястремского.")
    seed: int | None = Field(default=None,
                             ge=0,
                             le=2**32 - 1,
                             description="Seed расчётов.")


def validate(state: SessionState) -> list[StageError]:
    """Проверяет предусловия S0.

    Args:
        state: состояние сессии.

    Returns:
        list[StageError]: пустой список (S0 — первая стадия).
    """
    return []


def describe_control_point(state: SessionState) -> ControlPoint:
    """Описывает CP1 — редактирование конфигурации.

    Args:
        state: состояние сессии.

    Returns:
        ControlPoint: CP со стадией ``S0`` и полями конфигурации.
    """
    config = state.config
    return ControlPoint(
        stage_id=StageId.S0,
        title="CP1",
        description=
        "Конфигурация исследования: автоматизация, визуализация, θ, seed.",
        fields=[
            FieldSpec(
                name="automation.enabled",
                type=FieldType.BOOLEAN,
                required=False,
                default=config.automation.enabled,
                description="Идти без остановки на CP.",
            ),
            FieldSpec(
                name="yastremsky_theta",
                type=FieldType.FLOAT,
                required=False,
                default=config.yastremsky_theta,
                range=(0.001, 10.0),
                description="θ критерия Ястремского.",
            ),
            FieldSpec(
                name="seed",
                type=FieldType.INTEGER,
                required=False,
                default=config.seed,
                range=(0.0, float(2**32 - 1)),
                description="Seed всех случайных операций.",
            ),
        ],
        defaults={
            "automation.enabled": config.automation.enabled,
            "yastremsky_theta": config.yastremsky_theta,
            "seed": config.seed,
        },
        validators=["yastremsky_theta > 0", "seed >= 0"],
        preview_artifacts=[],
        required=config.control_points.is_required(StageId.S0),
        allow_skip=config.control_points.allow_skip,
    )


def run(state: SessionState, params: S0Params) -> StageResult:
    """Выполняет S0 — применяет конфигурацию.

    Args:
        state: состояние сессии.
        params: параметры CP1.

    Returns:
        StageResult: результат стадии.

    Raises:
        NotImplementedError: тело реализуется в шаге 3c.
    """
    raise NotImplementedError("TODO(3c)")


SPEC = StageSpec(
    stage_id=StageId.S0,
    depends_on=DEPENDENCIES[StageId.S0],
    params_model=S0Params,
    fn=run,
    control_point=describe_control_point,
    validate=validate,
    requires_control_point=True,
)

__all__ = ["SPEC", "S0Params", "describe_control_point", "run", "validate"]
