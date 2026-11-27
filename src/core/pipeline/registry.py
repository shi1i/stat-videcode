"""Реестр стадий: ``STAGES``, ``STAGE_SPECS`` и доступ к ним."""

from __future__ import annotations

import logging

from pydantic import BaseModel

from core.enums import StageId
from core.errors import InvalidStageTransition, MissingDependencyError
from core.pipeline.stage import FunctionStage, Stage, StageFn, StageSpec

logger = logging.getLogger(__name__)

#: Функции стадий (заполняется при импорте ``core.pipeline.stages``).
STAGES: dict[StageId, StageFn] = {}

#: Спецификации стадий (заполняется при импорте ``core.pipeline.stages``).
STAGE_SPECS: dict[StageId, StageSpec] = {}


def register(spec: StageSpec) -> None:
    """Регистрирует стадию в реестре.

    Args:
        spec: спецификация стадии.

    Raises:
        InvalidStageTransition: если стадия с таким ``stage_id`` уже зарегистрирована.
    """
    if spec.stage_id in STAGE_SPECS:
        raise InvalidStageTransition(
            f"стадия {spec.stage_id!r} уже зарегистрирована",
            stage_id=spec.stage_id.value)
    STAGE_SPECS[spec.stage_id] = spec
    STAGES[spec.stage_id] = spec.fn
    logger.debug("зарегистрирована стадия %s", spec.stage_id)


def get_spec(stage_id: StageId) -> StageSpec:
    """Возвращает спецификацию зарегистрированной стадии.

    Args:
        stage_id: идентификатор стадии.

    Returns:
        StageSpec: спецификация стадии.

    Raises:
        MissingDependencyError: если стадия не зарегистрирована.
    """
    try:
        return STAGE_SPECS[stage_id]
    except KeyError as exc:
        raise MissingDependencyError(
            f"стадия {stage_id!r} не зарегистрирована; импортируйте core.pipeline.stages",
            stage_id=stage_id.value,
        ) from exc


def get_stage(stage_id: StageId) -> StageFn:
    """Возвращает функцию зарегистрированной стадии.

    Args:
        stage_id: идентификатор стадии.

    Returns:
        StageFn: функция стадии ``(state, params) -> StageResult``.

    Raises:
        MissingDependencyError: если стадия не зарегистрирована.
    """
    try:
        return STAGES[stage_id]
    except KeyError as exc:
        raise MissingDependencyError(
            f"стадия {stage_id!r} не зарегистрирована; импортируйте core.pipeline.stages",
            stage_id=stage_id.value,
        ) from exc


def params_model(stage_id: StageId) -> type[BaseModel]:
    """Возвращает модель пользовательских параметров стадии.

    Args:
        stage_id: идентификатор стадии.

    Returns:
        type[BaseModel]: pydantic-модель параметров CP.

    Raises:
        MissingDependencyError: если стадия не зарегистрирована.
    """
    return get_spec(stage_id).params_model


def as_stage(stage_id: StageId) -> Stage:
    """Оборачивает зарегистрированную стадию в объект с интерфейсом ``Stage``.

    Args:
        stage_id: идентификатор стадии.

    Returns:
        Stage: адаптер ``FunctionStage`` над спецификацией стадии.
    """
    return FunctionStage(get_spec(stage_id))


def _reset() -> None:
    """Очищает реестр (только для тестов и повторной регистрации)."""
    STAGE_SPECS.clear()
    STAGES.clear()
    logger.debug("реестр стадий очищен")


__all__ = [
    "STAGES",
    "STAGE_SPECS",
    "as_stage",
    "get_spec",
    "get_stage",
    "params_model",
    "register",
]
