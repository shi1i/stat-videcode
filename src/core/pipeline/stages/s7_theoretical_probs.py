"""S7 ``theoretical_probs``: вероятности интервалов по каждому закону (без CP)."""

from __future__ import annotations

import logging

from pydantic import BaseModel, ConfigDict

from core.domain.distributions import TheoreticalProbs
from core.domain.results import StageError, StageResult
from core.domain.session import SessionState
from core.distributions.families import get_family
from core.distributions.probs import discrete_probs, interval_probs
from core.enums import StageId
from core.pipeline.graph import DEPENDENCIES
from core.pipeline.stage import StageSpec

logger = logging.getLogger(__name__)


class S7Params(BaseModel):
    """Параметры S7: пользовательский ввод не требуется."""

    model_config = ConfigDict(extra="forbid")


def validate(state: SessionState) -> list[StageError]:
    """Проверяет предусловия S7.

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
                message="S7 требует оценки параметров (S5)",
                stage_id=StageId.S7,
            ))
    if state.histogram is None or not state.histogram.bin_edges:
        errors.append(
            StageError(
                code="missing_histogram",
                message="S7 требует интервалы гистограммы (S3)",
                stage_id=StageId.S7,
            ))
    return errors


def run(state: SessionState, params: S7Params) -> StageResult:
    """Считает вероятности попадания в интервалы S3 для каждого закона.

    Args:
        state: состояние сессии (мутируется: ``probs``).
        params: пустые параметры стадии.

    Returns:
        StageResult: ``outputs["probs"]`` — вероятности по законам.
    """
    histogram = state.histogram
    variation = state.variation
    if histogram is None or not histogram.bin_edges:
        return StageResult.failure(
            StageId.S7,
            [
                StageError(
                    code="missing_histogram",
                    message="нет интервалов гистограммы (S3)",
                    stage_id=StageId.S7,
                )
            ],
            revision=0,
        )

    probs_map: dict[object, TheoreticalProbs] = {}
    warnings: list[str] = []
    for dist_id, estimates in state.estimates.items():
        if not estimates.success:
            continue
        family = get_family(dist_id)
        try:
            if family.is_discrete:
                values = (variation.unique_values
                          if variation is not None else []) or []
                probs_map[dist_id] = discrete_probs(family, estimates, values)
            else:
                probs_map[dist_id] = interval_probs(family, estimates,
                                                    histogram.bin_edges)
        except Exception as exc:  # noqa: BLE001
            logger.exception("S7: вероятности для %s не посчитаны", dist_id)
            warnings.append(
                f"{dist_id.value}: ошибка расчёта вероятностей ({type(exc).__name__})"
            )

    if not probs_map:
        return StageResult.failure(
            StageId.S7,
            [
                StageError(
                    code="no_probs",
                    message=
                    "не удалось посчитать вероятности ни для одного закона",
                    stage_id=StageId.S7,
                )
            ],
            revision=0,
            warnings=warnings,
        )

    state.probs = probs_map
    logger.debug("S7: вероятности посчитаны для %d законов", len(probs_map))
    return StageResult.success(
        StageId.S7,
        outputs={"probs": probs_map},
        revision=0,
        input_hash="",
        params_hash="",
        warnings=warnings,
    )


SPEC = StageSpec(
    stage_id=StageId.S7,
    depends_on=DEPENDENCIES[StageId.S7],
    params_model=S7Params,
    fn=run,
    control_point=None,
    validate=validate,
    requires_control_point=False,
)

__all__ = ["SPEC", "S7Params", "run", "validate"]
