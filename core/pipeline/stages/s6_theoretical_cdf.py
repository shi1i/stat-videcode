"""S6 ``theoretical_cdf``: теоретическая CDF по каждому закону (без CP)."""

from __future__ import annotations

import logging

from pydantic import BaseModel, ConfigDict

from core.domain.results import StageError, StageResult
from core.domain.session import SessionState
from core.enums import StageId
from core.pipeline.graph import DEPENDENCIES
from core.pipeline.stage import StageSpec

logger = logging.getLogger(__name__)


class S6Params(BaseModel):
    """Параметры S6: пользовательский ввод не требуется."""

    model_config = ConfigDict(extra="forbid")


def validate(state: SessionState) -> list[StageError]:
    """Проверяет предусловия S6.

    Args:
        state: состояние сессии.

    Returns:
        list[StageError]: пустой список (заготовка).
    """
    return []


def run(state: SessionState, params: S6Params) -> StageResult:
    """Выполняет S6 — расчёт теоретических CDF.

    Args:
        state: состояние сессии.
        params: пустые параметры стадии.

    Returns:
        StageResult: результат стадии.

    Raises:
        NotImplementedError: тело реализуется в шаге 3c.
    """
    raise NotImplementedError("TODO(3c)")


SPEC = StageSpec(
    stage_id=StageId.S6,
    depends_on=DEPENDENCIES[StageId.S6],
    params_model=S6Params,
    fn=run,
    control_point=None,
    validate=validate,
    requires_control_point=False,
)

__all__ = ["SPEC", "S6Params", "run", "validate"]
