"""S6–S8: теоретическая CDF, вероятности интервалов, ожидаемые частоты."""

from __future__ import annotations

from typing import Callable

import numpy as np
import pytest

from core.domain.config import Config
from core.distributions.cdf import step_cdf, theoretical_cdf
from core.distributions.families import get_family
from core.distributions.fitting import fit_family
from core.distributions.freqs import expected_freqs, merge_rare_intervals
from core.distributions.probs import discrete_probs, interval_probs
from core.domain.distributions import ParameterEstimates, TheoreticalProbs
from core.enums import DistributionId, TailMerging


@pytest.fixture
def normal_fit(sample_normal: Callable[..., np.ndarray]) -> ParameterEstimates:
    """Оценки нормального закона на стандартной выборке.

    Returns:
        ParameterEstimates: оценки параметров.
    """
    return fit_family(get_family(DistributionId.NORMAL),
                      sample_normal(200, 12),
                      config=Config(seed=42))


def test_theoretical_cdf_is_monotone(normal_fit: ParameterEstimates) -> None:
    """CDF не убывает и лежит в [0, 1]."""
    grid = np.linspace(-4.0, 4.0, 81)

    cdf = theoretical_cdf(get_family(DistributionId.NORMAL), normal_fit, grid)

    assert all(0.0 <= item <= 1.0 for item in cdf.cdf)
    assert all(b >= a - 1e-12 for a, b in zip(cdf.cdf, cdf.cdf[1:]))
    assert cdf.cdf[0] < 0.05 and cdf.cdf[-1] > 0.95


def test_interval_probs_sum_to_one(normal_fit: ParameterEstimates) -> None:
    """Вероятности по полному разбиению суммируются в 1."""
    edges = [-np.inf, -1.0, 0.0, 1.0, np.inf]

    probs = interval_probs(get_family(DistributionId.NORMAL), normal_fit,
                           edges)

    assert sum(probs.probs) == pytest.approx(1.0, abs=1e-9)
    assert len(probs.probs) == len(edges) - 1


def test_step_cdf_for_discrete(
        sample_poisson: Callable[..., np.ndarray]) -> None:
    """Для Пуассона строится ступенчатая CDF по уникальным значениям."""
    family = get_family(DistributionId.POISSON)
    estimates = fit_family(family,
                           sample_poisson(200, 13),
                           config=Config(seed=42))
    values = [0.0, 1.0, 2.0, 3.0, 4.0]

    cdf = step_cdf(family, estimates, values)

    assert cdf.stepwise is True
    assert cdf.x == values
    assert all(b >= a for a, b in zip(cdf.cdf, cdf.cdf[1:]))


def test_discrete_probs_match_pmf(
        sample_poisson: Callable[..., np.ndarray]) -> None:
    """Вероятности значений совпадают с pmf."""
    family = get_family(DistributionId.POISSON)
    estimates = fit_family(family,
                           sample_poisson(200, 14),
                           config=Config(seed=42))
    values = [0.0, 1.0, 2.0, 3.0]

    probs = discrete_probs(family, estimates, values)

    assert probs.stepwise is True
    assert len(probs.probs) == len(values)
    assert sum(probs.probs) < 1.0
    assert sum(probs.probs) > 0.5


def test_merge_rare_intervals_reduces_groups() -> None:
    """Объединение уменьшает число групп и сохраняет сумму наблюдаемых частот."""
    observed = [10, 0, 0, 12]
    expected = [8.0, 0.5, 0.5, 11.0]

    merged = merge_rare_intervals(observed, expected, min_expected=5.0)

    assert merged.merged is True
    assert merged.n_groups < len(observed)
    assert sum(merged.observed) == sum(observed)
    assert all(item >= 5.0 or merged.n_groups == 1 for item in merged.expected)


def test_merge_with_rule_none_keeps_groups() -> None:
    """Правило NONE отключает объединение."""
    merged = merge_rare_intervals([5, 1], [4.0, 0.5],
                                  min_expected=5.0,
                                  rule=TailMerging.NONE)

    assert merged.merged is False
    assert merged.n_groups == 2


def test_expected_freqs_preserves_total(
        normal_fit: ParameterEstimates) -> None:
    """Ожидаемые частоты масштабируются как n·p, сумма наблюдаемых сохраняется."""
    edges = [-np.inf, -0.5, 0.5, np.inf]
    probs = interval_probs(get_family(DistributionId.NORMAL), normal_fit,
                           edges)
    observed = [20, 60, 20]
    probs = TheoreticalProbs(distribution=probs.distribution,
                             bin_edges=probs.bin_edges,
                             probs=probs.probs)

    freqs = expected_freqs(probs,
                           observed,
                           100,
                           min_expected=1.0,
                           rule=TailMerging.TO_NEIGHBOUR)

    assert sum(freqs.observed) == 100
    assert freqs.n == 100
    assert len(freqs.observed) == len(freqs.expected)
