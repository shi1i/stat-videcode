"""S9 ``goodness_of_fit`` (CP5): критерии согласия по каждому закону."""

from __future__ import annotations

import logging

from pydantic import ValidationError

from core.criteria.engine import applicability, evaluate_family
from core.domain.control import ControlPoint
from core.domain.criteria import CriteriaResult
from core.domain.results import StageError, StageResult
from core.domain.session import SessionState
from core.enums import CriterionId, StageId
from core.errors import errors_from_pydantic
from core.pipeline.graph import DEPENDENCIES
from core.pipeline.stage import StageSpec
from core.pipeline.stages.s5_parameter_estimation import (
    S59Params,
    build_settings,
    describe_control_point as _describe_cp5,
)

logger = logging.getLogger(__name__)


class S9Params(S59Params):
    """Параметры CP5 для S9: критерии, α, порог объединения, θ, правило объединения."""


def validate(state: SessionState) -> list[StageError]:
    """Проверяет предусловия S9.

    Args:
        state: состояние сессии.

    Returns:
        list[StageError]: проблемы зависимостей и применимости.
    """
    errors: list[StageError] = []
    if not state.estimates:
        errors.append(
            StageError(
                code="missing_estimates",
                message="S9 требует оценки параметров (S5)",
                stage_id=StageId.S9,
            ))
    if not state.freqs:
        errors.append(
            StageError(
                code="missing_freqs",
                message="S9 требует ожидаемые частоты (S8)",
                stage_id=StageId.S9,
            ))
    min_bins = state.config.computation.min_bins_for_chi2
    for dist_id, freqs in state.freqs.items():
        if len(freqs.observed) < min_bins:
            logger.debug(
                "S9: у %s всего %d интервалов (< %d): χ² может быть неприменим",
                dist_id,
                len(freqs.observed),
                min_bins,
            )
    return errors


def describe_control_point(state: SessionState) -> ControlPoint:
    """Описывает CP5 для стадии S9 (та же CP, что и у S5).

    Args:
        state: состояние сессии.

    Returns:
        ControlPoint: CP с ``stage_id=S9``.
    """
    return _describe_cp5(state).model_copy(update={"stage_id": StageId.S9})


def run(state: SessionState, params: S9Params) -> StageResult:
    """Считает критерии согласия для всех подогнанных законов.

    Args:
        state: состояние сессии (мутируется: ``criteria_results``, ``criteria_settings``).
        params: параметры CP5.

    Returns:
        StageResult: ``outputs["results"]`` — результаты критериев по законам.
    """
    if not state.estimates:
        return StageResult.failure(
            StageId.S9,
            [
                StageError(
                    code="missing_estimates",
                    message="нет оценок параметров (S5)",
                    stage_id=StageId.S9,
                )
            ],
            revision=0,
        )

    try:
        settings = build_settings(state, params)
    except ValidationError as exc:
        return StageResult.failure(StageId.S9,
                                   errors_from_pydantic(exc,
                                                        stage_id=StageId.S9),
                                   revision=0)

    state.criteria_settings = settings
    results_map: dict[object, list[CriteriaResult]] = {}
    warnings: list[str] = []

    for dist_id in state.estimates:
        for criterion in settings.criteria:
            ok, reason = applicability(state, dist_id, criterion)
            if not ok:
                logger.debug("S9: %s неприменим для %s (%s)", criterion.value,
                             dist_id, reason)
        results_map[dist_id] = evaluate_family(state, dist_id, settings)
        warnings.extend(f"{dist_id.value}/{item.criterion.value}: {warning}"
                        for item in results_map[dist_id]
                        for warning in item.warnings)

    applicable_total = sum(1 for items in results_map.values()
                           for item in items if item.applicable)
    if not applicable_total:
        return StageResult.failure(
            StageId.S9,
            [
                StageError(
                    code="no_applicable_criteria",
                    message="ни один критерий не применим ни к одному закону",
                    stage_id=StageId.S9,
                )
            ],
            revision=0,
            warnings=warnings,
        )

    state.criteria_results = results_map
    logger.debug(
        "S9: критерии=%s, применимых результатов=%d",
        [criterion.value for criterion in settings.criteria],
        applicable_total,
    )
    return StageResult.success(
        StageId.S9,
        outputs={"results": results_map},
        revision=0,
        input_hash="",
        params_hash="",
        warnings=warnings,
    )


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
