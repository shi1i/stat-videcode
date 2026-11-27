"""Критерий Романовского: R = (χ² − k) / sqrt(2k) поверх χ² из scipy."""

from __future__ import annotations

import math

import pytest
from scipy import stats

from core.criteria.romanovsky import run_romanovsky
from core.domain.criteria import CriteriaSettings
from core.enums import CriterionId, Decision


def _settings() -> CriteriaSettings:
    """Настройки критериев для теста.

    Returns:
        CriteriaSettings: настройки с α=0.05.
    """
    return CriteriaSettings(criteria=[CriterionId.ROMANOVSKY], alpha=0.05)


def test_romanovsky_matches_arithmetic() -> None:
    """R совпадает с ручной формулой поверх scipy.stats.chisquare."""
    observed = [12.0, 10.0, 14.0, 9.0, 5.0]
    expected = [10.0, 11.0, 13.0, 10.0, 6.0]
    chi2_result = stats.chisquare(observed, expected)
    chi2 = float(chi2_result.statistic)
    dof = len(observed) - 1

    result = run_romanovsky(chi2, dof, _settings())

    expected_r = (chi2 - dof) / math.sqrt(2.0 * dof)
    assert result.statistic == pytest.approx(expected_r, rel=1e-12)
    assert result.dof == dof


def test_romanovsky_accepts_when_abs_r_below_three() -> None:
    """При |R| < 3 гипотеза не отвергается."""
    dof = 5
    chi2 = float(dof) + 1.0

    result = run_romanovsky(chi2, dof, _settings())

    assert abs(result.statistic) < 3.0
    assert result.decision is Decision.ACCEPT


def test_romanovsky_rejects_when_abs_r_above_three() -> None:
    """При |R| >= 3 гипотеза отвергается."""
    dof = 5
    chi2 = float(dof) + 10.0 * math.sqrt(2.0 * dof)

    result = run_romanovsky(chi2, dof, _settings())

    assert abs(result.statistic) > 3.0
    assert result.decision is Decision.REJECT


def test_romanovsky_not_applicable_without_dof() -> None:
    """k <= 0 делает критерий неприменимым."""
    result = run_romanovsky(3.0, 0, _settings())

    assert result.applicable is False
    assert result.decision is Decision.NOT_APPLICABLE
