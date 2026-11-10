"""S9 ``goodness_of_fit`` (CP5): критерии согласия по каждому закону."""

from __future__ import annotations

import logging

from core.domain.control import ControlPoint
from core.domain.results import StageError, StageResult
from core.domain.session import SessionState
from core.enums import StageId
from core.pipeline.graph import DEPENDENCIES
from core.pipeline.stage import StageSpec
from core.pipeline.stages.s5_parameter_estimation import (
    S59Params,
    describe_control_point as _describe_cp5,
)

logger = logging.getLogger(__name__)


class S9Params(S59Params):
    """Параметры CP5 для S9: критерии, α, порог объединения, θ."""


def validate(state: SessionState) -> list[StageError]:
    """Проверяет предусловия S9.

    Args:
        state: состояние сессии.

    Returns:
        list[StageError]: пустой список (заготовка).
    """
    return []


def describe_control_point(state: SessionState) -> ControlPoint:
    """Описывает CP5 для стадии S9 (та же CP, что и у S5).

    Args:
        state: состояние сессии.

    Returns:
        ControlPoint: CP с ``stage_id=S9`` и полями критериев.
    """
    base = _describe_cp5(state)
    return base.model_copy(update={"stage_id": StageId.S9})


def run(state: SessionState, params: S9Params) -> StageResult:
    """Выполняет S9 — расчёт критериев согласия.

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
    stage_id=StageId.S9,
    depends_on=DEPENDENCIES[StageId.S9],
    params_model=S9Params,
    fn=run,
    control_point=describe_control_point,
    validate=validate,
    requires_control_point=True,
)

__all__ = ["SPEC", "S9Params", "describe_control_point", "run", "validate"]
