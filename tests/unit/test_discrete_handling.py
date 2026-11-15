"""Обработка дискретных законов: ступенчатая ЭФР/CDF, pmf, неприменимость KS."""

from __future__ import annotations

from typing import Callable

import numpy as np

from core.criteria.engine import applicability
from core.distributions.families import get_family
from core.distributions.fitting import fit_family
from core.domain.config import Config
from core.domain.session import SessionState
from core.enums import CriterionId, DistributionId, StageStatus
from core.pipeline.stages.s2_variation_series import S2Params
from core.pipeline.stages.s2_variation_series import run as run_s2
from core.pipeline.stages.s3_edf_histogram import S3Params
from core.pipeline.stages.s3_edf_histogram import run as run_s3
from core.pipeline.stages.s6_theoretical_cdf import S6Params
from core.pipeline.stages.s6_theoretical_cdf import run as run_s6
from core.pipeline.stages.s7_theoretical_probs import S7Params
from core.pipeline.stages.s7_theoretical_probs import run as run_s7


def _prepared_discrete(make_state: Callable[..., SessionState],
                       values: np.ndarray) -> SessionState:
    """Готовит состояние с дискретным рядом и оценкой Пуассона.

    Args:
        make_state: фабрика состояний.
        values: дискретные наблюдения.

    Returns:
        SessionState: состояние с вариационным рядом, гистограммой и оценками.
    """
    state = make_state(values, discrete=True)
    run_s2(state, S2Params())
    run_s3(state, S3Params())
    family = get_family(DistributionId.POISSON)
    state.estimates = {
        DistributionId.POISSON: fit_family(family,
                                           values,
                                           config=Config(seed=42))
    }
    return state


def test_s3_stepwise_edf_for_discrete(
        make_state: Callable[..., SessionState],
        sample_poisson: Callable[..., np.ndarray]) -> None:
    """ЭФР дискретных данных ступенчата и опирается на частости по значениям."""
    state = _prepared_discrete(make_state, sample_poisson(120, 31))

    edf = state.edf
    assert edf is not None
    assert edf.stepwise is True
    assert edf.x == state.variation.unique_values
    assert sum(state.histogram.counts) == 120


def test_s6_uses_step_cdf_for_discrete(
        make_state: Callable[..., SessionState],
        sample_poisson: Callable[..., np.ndarray]) -> None:
    """S6 строит ступенчатую CDF для дискретного закона."""
    state = _prepared_discrete(make_state, sample_poisson(120, 32))

    result = run_s6(state, S6Params())

    assert result.status is StageStatus.DONE
    cdf = state.cdf[DistributionId.POISSON]
    assert cdf.stepwise is True
    assert cdf.x == state.variation.unique_values


def test_s7_uses_discrete_probs(
        make_state: Callable[..., SessionState],
        sample_poisson: Callable[..., np.ndarray]) -> None:
    """S7 считает вероятности значений через pmf."""
    state = _prepared_discrete(make_state, sample_poisson(120, 33))

    result = run_s7(state, S7Params())

    assert result.status is StageStatus.DONE
    probs = state.probs[DistributionId.POISSON]
    assert probs.stepwise is True
    assert len(probs.probs) == len(state.variation.unique_values)


def test_ks_not_applicable_for_discrete(
        make_state: Callable[..., SessionState],
        sample_poisson: Callable[..., np.ndarray]) -> None:
    """KS помечается неприменимым для дискретного закона."""
    state = _prepared_discrete(make_state, sample_poisson(120, 34))

    ok, reason = applicability(state, DistributionId.POISSON,
                               CriterionId.KOLMOGOROV)

    assert ok is False
    assert reason == "ks_discrete_not_applicable"
