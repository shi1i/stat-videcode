"""S1 ``data_input`` (CP2): загрузка данных и подтверждение контекста."""

from __future__ import annotations

import logging

from pydantic import BaseModel, ConfigDict, Field

from core.domain.control import ControlPoint, FieldSpec
from core.domain.dataset import DataContext
from core.domain.results import StageError, StageResult
from core.domain.session import SessionState
from core.enums import FieldType, StageId
from core.pipeline.graph import DEPENDENCIES
from core.pipeline.stage import StageSpec

logger = logging.getLogger(__name__)


class S1Params(BaseModel):
    """Параметры CP2: наблюдения и контекст данных."""

    model_config = ConfigDict(extra="forbid")

    data: list[float] | None = Field(default=None,
                                     description="Наблюдения для анализа.")
    context: DataContext | None = Field(default=None,
                                        description="Контекст данных.")
    context_confirmed: bool = Field(
        default=False, description="Подтверждён ли контекст пользователем.")


def validate(state: SessionState) -> list[StageError]:
    """Проверяет предусловия S1.

    Args:
        state: состояние сессии.

    Returns:
        list[StageError]: пустой список (заготовка).
    """
    return []


def describe_control_point(state: SessionState) -> ControlPoint:
    """Описывает CP2 — подтверждение/корректировка данных и контекста.

    Args:
        state: состояние сессии.

    Returns:
        ControlPoint: CP со стадией ``S1``.
    """
    defaults: dict[str, object] = {"context_confirmed": False}
    if state.dataset is not None:
        defaults["data"] = list(state.dataset.values)
    if state.context is not None:
        defaults["context"] = state.context.model_dump(mode="json")
    return ControlPoint(
        stage_id=StageId.S1,
        title="CP2",
        description=
        "Подтверждение данных и контекста: тип величины, единицы, ограничения.",
        fields=[
            FieldSpec(
                name="data",
                type=FieldType.ARRAY,
                required=False,
                items=FieldSpec(name="value",
                                type=FieldType.FLOAT,
                                required=True),
                description="Наблюдения (можно скорректировать).",
            ),
            FieldSpec(
                name="context",
                type=FieldType.OBJECT,
                required=False,
                description="Контекст данных (DataContext).",
            ),
            FieldSpec(
                name="context_confirmed",
                type=FieldType.BOOLEAN,
                required=False,
                default=False,
                description="Подтверждён ли контекст.",
            ),
        ],
        defaults=defaults,
        validators=["data non_empty", "context применим к данным"],
        preview_artifacts=["dataset_preview", "validation"],
        required=state.config.control_points.is_required(StageId.S1),
        allow_skip=state.config.control_points.allow_skip,
    )


def run(state: SessionState, params: S1Params) -> StageResult:
    """Выполняет S1 — загрузка и валидация данных.

    Args:
        state: состояние сессии.
        params: параметры CP2.

    Returns:
        StageResult: результат стадии.

    Raises:
        NotImplementedError: тело реализуется в шаге 3c.
    """
    raise NotImplementedError("TODO(3c)")


SPEC = StageSpec(
    stage_id=StageId.S1,
    depends_on=DEPENDENCIES[StageId.S1],
    params_model=S1Params,
    fn=run,
    control_point=describe_control_point,
    validate=validate,
    requires_control_point=True,
)

__all__ = ["SPEC", "S1Params", "describe_control_point", "run", "validate"]
