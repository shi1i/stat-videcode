"""S8 ``theoretical_freqs``: ожидаемые частоты ``n·p`` и объединение редких интервалов."""

from __future__ import annotations

import logging

from pydantic import BaseModel, ConfigDict

from core.domain.distributions import TheoreticalFreqs
from core.domain.results import StageError, StageResult
from core.domain.session import SessionState
from core.distributions.families import get_family
from core.distributions.freqs import expected_freqs
from core.enums import StageId, TailMerging
from core.pipeline.graph import DEPENDENCIES
from core.pipeline.stage import StageSpec

logger = logging.getLogger(__name__)


class S8Params(BaseModel):
    """Параметры S8: пользовательский ввод не требуется."""

    model_config = ConfigDict(extra="forbid")


def validate(state: SessionState) -> list[StageError]:
    """Проверяет предусловия S8.

    Args:
        state: состояние сессии.

    Returns:
        list[StageError]: проблемы зависимостей.
    """
    errors: list[StageError] = []
    if not state.probs:
        errors.append(
            StageError(
                code="missing_probs",
                message="S8 требует теоретические вероятности (S7)",
                stage_id=StageId.S8,
            ))
    if state.dataset is None or not state.dataset.values:
        errors.append(
            StageError(
                code="missing_dataset",
                message="S8 требует загруженные данные (S1)",
                stage_id=StageId.S8,
            ))
    return errors


def run(state: SessionState, params: S8Params) -> StageResult:
    """Считает ожидаемые частоты и объединяет редкие интервалы.

    Args:
        state: состояние сессии (мутируется: ``freqs``).
        params: пустые параметры стадии.

    Returns:
        StageResult: ``outputs["freqs"]`` — частоты по законам.
    """
    if state.dataset is None or not state.dataset.values:
        return StageResult.failure(
            StageId.S8,
            [
                StageError(
                    code="missing_dataset",
                    message="нет данных для расчёта частот",
                    stage_id=StageId.S8,
                )
            ],
            revision=0,
        )
    if not state.probs:
        return StageResult.failure(
            StageId.S8,
            [
                StageError(
                    code="missing_probs",
                    message="нет теоретических вероятностей (S7)",
                    stage_id=StageId.S8,
                )
            ],
            revision=0,
        )

    settings = state.criteria_settings
    computation = state.config.computation
    min_expected = (float(settings.min_expected) if settings is not None else
                    float(computation.min_expected))
    merge_rule = (settings.merge_rule
                  if settings is not None else TailMerging.TO_NEIGHBOUR)

    histogram = state.histogram
    variation = state.variation
    freqs_map: dict[object, TheoreticalFreqs] = {}
    warnings: list[str] = []

    for dist_id, probs in state.probs.items():
        family = get_family(dist_id)
        if family.is_discrete:
            observed = list(variation.counts) if variation is not None else []
        else:
            observed = list(histogram.counts) if histogram is not None else []
        if len(observed) != len(probs.probs):
            warnings.append(
                f"{dist_id.value}: число интервалов гистограммы ({len(observed)}) "
                f"не совпало с числом вероятностей ({len(probs.probs)})")
            continue
        try:
            freqs_map[dist_id] = expected_freqs(
                probs,
                observed,
                int(state.dataset.n),
                min_expected=min_expected,
                rule=merge_rule,
            )
        except Exception as exc:  # noqa: BLE001
            logger.exception("S8: частоты для %s не посчитаны", dist_id)
            warnings.append(
                f"{dist_id.value}: ошибка расчёта частот ({type(exc).__name__})"
            )

    if not freqs_map:
        return StageResult.failure(
            StageId.S8,
            [
                StageError(
                    code="no_freqs",
                    message=
                    "не удалось рассчитать частоты ни для одного закона",
                    stage_id=StageId.S8,
                )
            ],
            revision=0,
            warnings=warnings,
        )

    state.freqs = freqs_map
    logger.debug("S8: частоты посчитаны для %d законов", len(freqs_map))
    return StageResult.success(
        StageId.S8,
        outputs={"freqs": freqs_map},
        revision=0,
        input_hash="",
        params_hash="",
        warnings=warnings,
    )


SPEC = StageSpec(
    stage_id=StageId.S8,
    depends_on=DEPENDENCIES[StageId.S8],
    params_model=S8Params,
    fn=run,
    control_point=None,
    validate=validate,
    requires_control_point=False,
)

__all__ = ["SPEC", "S8Params", "run", "validate"]
