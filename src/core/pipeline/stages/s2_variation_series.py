"""S2 ``variation_series``: сортировка, ранги, характеристики ряда (без CP)."""

from __future__ import annotations

import logging

import numpy as np
from pydantic import BaseModel, ConfigDict
from scipy import stats

from core.domain.results import StageError, StageResult
from core.domain.session import SessionState
from core.domain.variation import BinningSpec, VariationSeries
from core.enums import BinningRule, StageId
from core.pipeline.graph import DEPENDENCIES
from core.pipeline.stage import StageSpec

logger = logging.getLogger(__name__)


class S2Params(BaseModel):
    """Параметры S2: стадия автономна, пользовательский ввод не требуется."""

    model_config = ConfigDict(extra="forbid")


def _binning(values: np.ndarray, discrete: bool,
             state: SessionState) -> BinningSpec:
    """Строит правило разбиения и границы интервалов.

    Args:
        values: отсортированные наблюдения.
        discrete: трактуется ли выборка как дискретная.
        state: состояние сессии (настройки расчётов).

    Returns:
        BinningSpec: правило, число интервалов и границы.
    """
    computation = state.config.computation
    if discrete:
        unique = np.unique(values)
        edges = np.concatenate(([unique[0] - 0.5], unique + 0.5))
        return BinningSpec(
            rule=BinningRule.UNIQUE,
            n_bins=int(unique.size),
            bin_edges=[float(item) for item in edges],
            manual=False,
            min_expected=float(computation.min_expected),
        )

    rule = computation.binning_rule
    if rule is BinningRule.MANUAL and computation.manual_bin_edges:
        edges = np.asarray(computation.manual_bin_edges, dtype=float)
        return BinningSpec(
            rule=BinningRule.MANUAL,
            n_bins=int(edges.size - 1),
            bin_edges=[float(item) for item in edges],
            manual=True,
            min_expected=float(computation.min_expected),
        )

    bins: int | str = {
        BinningRule.STURGES: "sturges",
        BinningRule.SCOTT: "scott",
        BinningRule.FD: "fd",
    }.get(rule, "sturges")
    edges = np.histogram_bin_edges(values, bins=bins)
    if edges.size - 1 > computation.max_bins:
        edges = np.histogram_bin_edges(values, bins=int(computation.max_bins))
    return BinningSpec(
        rule=rule if rule is not BinningRule.MANUAL else BinningRule.STURGES,
        n_bins=int(edges.size - 1),
        bin_edges=[float(item) for item in edges],
        manual=False,
        min_expected=float(computation.min_expected),
    )


def validate(state: SessionState) -> list[StageError]:
    """Проверяет предусловия S2.

    Args:
        state: состояние сессии.

    Returns:
        list[StageError]: проблемы данных (пустой список при готовности).
    """
    errors: list[StageError] = []
    if state.dataset is None or not state.dataset.values:
        errors.append(
            StageError(
                code="missing_dataset",
                message="S2 требует загруженный набор данных (S1)",
                stage_id=StageId.S2,
            ))
    return errors


def run(state: SessionState, params: S2Params) -> StageResult:
    """Строит вариационный ряд: сортировка, ранги, характеристики, разбиение.

    Args:
        state: состояние сессии (мутируется: ``variation``, ``artifacts['binning']``).
        params: пустые параметры стадии.

    Returns:
        StageResult: ``outputs`` с ``variation`` и ``binning``.
    """
    if state.dataset is None or not state.dataset.values:
        return StageResult.failure(
            StageId.S2,
            [
                StageError(
                    code="missing_dataset",
                    message="нет данных для построения вариационного ряда",
                    stage_id=StageId.S2,
                )
            ],
            revision=0,
        )

    values = np.sort(np.asarray(state.dataset.values, dtype=float))
    n = int(values.size)
    discrete = bool(
        state.context.is_discrete) if state.context is not None else bool(
            np.allclose(values, np.round(values)))

    unique, counts = np.unique(values, return_counts=True)
    ranks = stats.rankdata(values, method="average")
    mean = float(np.mean(values))
    variance = float(np.var(values, ddof=1)) if n > 1 else 0.0
    std = float(np.sqrt(max(variance, 0.0)))
    skewness = float(stats.skew(values,
                                bias=False)) if n > 2 and std > 0 else None
    kurtosis = float(stats.kurtosis(values, fisher=True,
                                    bias=False)) if n > 3 and std > 0 else None
    mode = float(unique[int(np.argmax(counts))])

    variation = VariationSeries(
        dataset_name=state.dataset.name,
        values=[float(item) for item in values],
        ranks=[float(item) for item in ranks],
        unique_values=[float(item) for item in unique],
        counts=[int(item) for item in counts],
        mean=mean,
        variance=variance,
        std=std,
        skewness=skewness,
        kurtosis=kurtosis,
        minimum=float(values[0]),
        maximum=float(values[-1]),
        median=float(np.median(values)),
        mode=mode,
        discrete=discrete,
    )
    binning = _binning(values, discrete, state)

    state.variation = variation
    state.artifacts["binning"] = binning.model_dump(mode="json")

    logger.debug("S2: n=%d, интервалов=%d, правило=%s", n, binning.n_bins,
                 binning.rule.value)
    return StageResult.success(
        StageId.S2,
        outputs={
            "variation": variation,
            "binning": binning.model_dump(mode="json")
        },
        revision=0,
        input_hash="",
        params_hash="",
    )


SPEC = StageSpec(
    stage_id=StageId.S2,
    depends_on=DEPENDENCIES[StageId.S2],
    params_model=S2Params,
    fn=run,
    control_point=None,
    validate=validate,
    requires_control_point=False,
)

__all__ = ["SPEC", "S2Params", "run", "validate"]
