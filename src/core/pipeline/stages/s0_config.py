"""S0 ``config`` (CP1): редактирование конфигурации сессии."""

from __future__ import annotations

import logging

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from core.domain.config import (
    AutomationConfig,
    ComputationConfig,
    Config,
    ControlPointConfig,
    VisualizationConfig,
)
from core.domain.control import ControlPoint, FieldSpec
from core.domain.results import StageError, StageResult
from core.domain.session import SessionState
from core.enums import FieldType, StageId
from core.errors import errors_from_pydantic
from core.pipeline.graph import DEPENDENCIES
from core.pipeline.stage import StageSpec

logger = logging.getLogger(__name__)

_MAX_SEED = 2**32 - 1


class S0Params(BaseModel):
    """Параметры CP1: редактируемое подмножество ``Config``."""

    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None,
                              min_length=1,
                              max_length=200,
                              description="Заголовок.")
    seed: int | None = Field(default=None,
                             ge=0,
                             le=_MAX_SEED,
                             description="Seed расчётов.")
    yastremsky_theta: float | None = Field(default=None,
                                           gt=0,
                                           description="θ Ястремского.")
    strict_input: bool | None = Field(default=None,
                                      description="Запрещать лишние поля CP.")
    automation: AutomationConfig | None = Field(
        default=None, description="Флаги автоматизации.")
    visualization: VisualizationConfig | None = Field(
        default=None, description="Флаги визуализации.")
    control_points: ControlPointConfig | None = Field(
        default=None, description="Политика CP.")
    computation: ComputationConfig | None = Field(
        default=None, description="Настройки расчётов.")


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
        ControlPoint: CP со стадией ``S0`` и полями из ``S0Params``.
    """
    config = state.config
    return ControlPoint(
        stage_id=StageId.S0,
        title="CP1",
        description=
        "Конфигурация исследования: заголовок, seed, θ, флаги, настройки расчётов.",
        fields=[
            FieldSpec(
                name="title",
                type=FieldType.STRING,
                required=False,
                default=config.title,
                description="Заголовок исследования.",
            ),
            FieldSpec(
                name="seed",
                type=FieldType.INTEGER,
                required=False,
                default=config.seed,
                range=(0.0, float(_MAX_SEED)),
                description="Seed всех случайных операций.",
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
                name="strict_input",
                type=FieldType.BOOLEAN,
                required=False,
                default=config.strict_input,
                description="Запрещать неизвестные поля в вводе CP.",
            ),
            FieldSpec(
                name="automation",
                type=FieldType.OBJECT,
                required=False,
                default=config.automation.model_dump(mode="json"),
                description="Флаги автоматизации по стадиям.",
            ),
            FieldSpec(
                name="visualization",
                type=FieldType.OBJECT,
                required=False,
                default=config.visualization.model_dump(mode="json"),
                description="Флаги визуализации для UI.",
            ),
            FieldSpec(
                name="control_points",
                type=FieldType.OBJECT,
                required=False,
                default=config.control_points.model_dump(mode="json"),
                description="Политика обязательности CP.",
            ),
            FieldSpec(
                name="computation",
                type=FieldType.OBJECT,
                required=False,
                default=config.computation.model_dump(mode="json"),
                description="Настройки расчётов.",
            ),
        ],
        defaults={
            "title": config.title,
            "seed": config.seed,
            "yastremsky_theta": config.yastremsky_theta,
            "strict_input": config.strict_input,
            "automation": config.automation.model_dump(mode="json"),
            "visualization": config.visualization.model_dump(mode="json"),
            "control_points": config.control_points.model_dump(mode="json"),
            "computation": config.computation.model_dump(mode="json"),
        },
        validators=[
            "seed >= 0", "yastremsky_theta > 0", "computation согласован"
        ],
        preview_artifacts=[],
        required=config.control_points.is_required(StageId.S0),
        allow_skip=config.control_points.allow_skip,
    )


def run(state: SessionState, params: S0Params) -> StageResult:
    """Применяет конфигурацию: собирает ``Config`` из текущей и новых значений.

    Args:
        state: состояние сессии (мутируется: ``state.config``).
        params: параметры CP1.

    Returns:
        StageResult: ``outputs["config"]`` — собранная ``Config``.
    """
    try:
        payload = state.config.model_dump(mode="json")
        payload.update(params.model_dump(mode="json", exclude_none=True))
        config = Config.model_validate(payload)
    except ValidationError as exc:
        logger.info("S0: конфигурация не прошла валидацию")
        return StageResult.failure(StageId.S0,
                                   errors_from_pydantic(exc,
                                                        stage_id=StageId.S0),
                                   revision=0)

    state.config = config
    logger.debug("S0: конфигурация применена (seed=%s, θ=%.3f)", config.seed,
                 config.yastremsky_theta)
    return StageResult.success(StageId.S0,
                               outputs={"config": config},
                               revision=0,
                               input_hash="",
                               params_hash="")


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
