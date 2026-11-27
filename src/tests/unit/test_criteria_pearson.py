"""Критерий Пирсона: сверка с scipy.stats.chisquare."""

from __future__ import annotations

import pytest
from scipy import stats

from core.criteria.pearson import run_pearson
from core.domain.criteria import CriteriaSettings
from core.domain.distributions import TheoreticalFreqs
from core.enums import CriterionId, Decision, DistributionId

OBSERVED = [12.0, 10.0, 14.0, 9.0, 5.0]
EXPECTED = [10.0, 11.0, 13.0, 10.0, 6.0]


def _freqs() -> TheoreticalFreqs:
    """Строит частоты для теста.

    Returns:
        TheoreticalFreqs: наблюдаемые и ожидаемые частоты одинаковой суммы.
    """
    return TheoreticalFreqs(
        distribution=DistributionId.NORMAL,
        bin_edges=[0.0, 1.0, 2.0, 3.0, 4.0, 5.0],
        observed=[int(item) for item in OBSERVED],
        expected=EXPECTED,
        n=int(sum(OBSERVED)),
        n_groups=len(OBSERVED),
    )


@pytest.mark.parametrize("n_params", [0, 1, 2])
def test_pearson_matches_scipy(n_params: int) -> None:
    """statistic, p-value и dof совпадают с scipy.stats.chisquare."""
    settings = CriteriaSettings(criteria=[CriterionId.PEARSON], alpha=0.05)

    result = run_pearson(_freqs(), settings, n_params=n_params)
    reference = stats.chisquare(OBSERVED, EXPECTED, ddof=n_params)

    assert result.applicable is True
    assert result.statistic == pytest.approx(float(reference.statistic),
                                             rel=1e-9)
    assert result.p_value == pytest.approx(float(reference.pvalue), rel=1e-9)
    assert result.dof == len(OBSERVED) - 1 - n_params
    assert result.decision in (Decision.ACCEPT, Decision.REJECT)


def test_pearson_accepts_good_fit() -> None:
    """Хорошее согласие даёт p-value > α и решение ACCEPT."""
    settings = CriteriaSettings(criteria=[CriterionId.PEARSON], alpha=0.05)
    freqs = TheoreticalFreqs(
        distribution=DistributionId.NORMAL,
        bin_edges=[0.0, 1.0, 2.0, 3.0],
        observed=[30, 40, 30],
        expected=[30.0, 40.0, 30.0],
        n=100,
        n_groups=3,
    )

    result = run_pearson(freqs, settings, n_params=0)

    assert result.statistic == pytest.approx(0.0, abs=1e-12)
    assert result.decision is Decision.ACCEPT


def test_pearson_not_applicable_with_single_bin() -> None:
    """Один интервал — критерий неприменим."""
    settings = CriteriaSettings(criteria=[CriterionId.PEARSON], alpha=0.05)
    freqs = TheoreticalFreqs(
        distribution=DistributionId.NORMAL,
        bin_edges=[0.0, 1.0],
        observed=[10],
        expected=[10.0],
        n=10,
        n_groups=1,
    )

    result = run_pearson(freqs, settings)

    assert result.applicable is False
    assert result.decision is Decision.NOT_APPLICABLE
