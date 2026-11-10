"""S6 ``theoretical_cdf``: теоретическая CDF по каждому закону (без CP)."""

from __future__ import annotations

import logging

import numpy as np
from pydantic import BaseModel, ConfigDict

from core.domain.distributions import TheoreticalCDF
from core.domain.results import StageError, StageResult
from core.domain.session import SessionState
from core.distributions.cdf import step_cdf, theoretical_cdf
from core.distributions.families import get_family
from core.enums import StageId
from core.pipeline.graph import DEPENDENCIES
from core.pipeline.stage import StageSpec

logger = logging.getLogger(__name__)

_GRID_POINTS = 200


class S6Params(BaseModel):
    """Параметры S6: пользовательский ввод не требуется."""

    model_config = ConfigDict(extra="forbid")


def validate(state: SessionState) -> list[StageError]:
    """Проверяет предусловия S6.

    Args:
        state: состояние сессии.

    Returns:
        list[StageError]: проблемы зависимостей.
    """
    errors: list[StageError] = []
    if not state.estimates:
        errors.append(
            StageError(
                code="missing_estimates",
                message="S6 требует оценки параметров (S5)",
                stage_id=StageId.S6,
            ))
    if state.variation is None:
        errors.append(
            StageError(
                code="missing_variation",
                message="S6 требует вариационный ряд (S2)",
                stage_id=StageId.S6,
            ))
    return errors


def run(state: SessionState, params: S6Params) -> StageResult:
    """Считает теоретические CDF для всех подогнанных законов.

    Args:
        state: состояние сессии (мутируется: ``cdf``).
        params: пустые параметры стадии.

    Returns:
        StageResult: ``outputs["cdf"]`` — CDF по законам.
    """
    variation = state.variation
    if variation is None or not variation.values:
        return StageResult.failure(
            StageId.S6,
            [
                StageError(
                    code="missing_variation",
                    message="нет вариационного ряда (S2)",
                    stage_id=StageId.S6,
                )
            ],
            revision=0,
        )

    cdf_map: dict[object, TheoreticalCDF] = {}
    warnings: list[str] = []
    grid = np.linspace(variation.minimum, variation.maximum, _GRID_POINTS)

    for dist_id, estimates in state.estimates.items():
        if not estimates.success:
            warnings.append(
                f"{dist_id.value}: подгонка не удалась, CDF не построена")
            continue
        family = get_family(dist_id)
        try:
            if family.is_discrete:
                cdf_map[dist_id] = step_cdf(
                    family, estimates, variation.unique_values
                    or variation.values)
            else:
                cdf_map[dist_id] = theoretical_cdf(family, estimates, grid)
        except Exception as exc:  # noqa: BLE001 - один закон не должен ронять стадию
            logger.exception("S6: CDF для %s не построена", dist_id)
            warnings.append(
                f"{dist_id.value}: ошибка расчёта CDF ({type(exc).__name__})")

    if not cdf_map:
        return StageResult.failure(
            StageId.S6,
            [
                StageError(
                    code="no_cdf",
                    message="не удалось построить ни одну теоретическую CDF",
                    stage_id=StageId.S6,
                )
            ],
            revision=0,
            warnings=warnings,
        )

    state.cdf = cdf_map
    logger.debug("S6: построено CDF для %d законов", len(cdf_map))
    return StageResult.success(
        StageId.S6,
        outputs={"cdf": cdf_map},
        revision=0,
        input_hash="",
        params_hash="",
        warnings=warnings,
    )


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
