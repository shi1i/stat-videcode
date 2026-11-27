"""Критерий Ястремского: I = (χ² − k) / sqrt(2k + 4θ)."""

from __future__ import annotations

import math

import pytest
from scipy import stats

from core.criteria.yastremsky import run_yastremsky
from core.domain.criteria import CriteriaSettings
from core.enums import CriterionId, Decision

OBSERVED = [12.0, 10.0, 14.0, 9.0, 5.0]
EXPECTED = [10.0, 11.0, 13.0, 10.0, 6.0]


@pytest.mark.parametrize("theta", [0.3, 0.5, 0.7])
def test_yastremsky_matches_arithmetic(theta: float) -> None:
    """I совпадает с ручной формулой для разных θ."""
    chi2_result = stats.chisquare(OBSERVED, EXPECTED)
    chi2 = float(chi2_result.statistic)
    dof = len(OBSERVED) - 1
    settings = CriteriaSettings(criteria=[CriterionId.YASTREMSKY],
                                alpha=0.05,
                                yastremsky_theta=theta)

    result = run_yastremsky(chi2, dof, theta, settings)

    expected_i = (chi2 - dof) / math.sqrt(2.0 * dof + 4.0 * theta)
    assert result.statistic == pytest.approx(expected_i, rel=1e-12)
    assert result.dof == dof


def test_yastremsky_accepts_when_i_below_three() -> None:
    """При I < 3 гипотеза не отвергается."""
    settings = CriteriaSettings(criteria=[CriterionId.YASTREMSKY], alpha=0.05)

    result = run_yastremsky(6.0, 5, 0.5, settings)

    assert result.statistic < 3.0
    assert result.decision is Decision.ACCEPT


def test_yastremsky_rejects_when_i_above_three() -> None:
    """При I >= 3 гипотеза отвергается."""
    settings = CriteriaSettings(criteria=[CriterionId.YASTREMSKY], alpha=0.05)

    result = run_yastremsky(60.0, 5, 0.5, settings)

    assert result.statistic > 3.0
    assert result.decision is Decision.REJECT


def test_yastremsky_smaller_theta_gives_larger_statistic() -> None:
    """С ростом θ знаменатель растёт, а I — убывает."""
    settings = CriteriaSettings(criteria=[CriterionId.YASTREMSKY], alpha=0.05)

    low = run_yastremsky(20.0, 6, 0.3, settings)
    high = run_yastremsky(20.0, 6, 0.7, settings)

    assert low.statistic > high.statistic
