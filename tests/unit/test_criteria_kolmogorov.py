"""Критерий Колмогорова: сверка с scipy.stats.kstest."""

from __future__ import annotations

from typing import Callable

import numpy as np
import pytest
from scipy import stats

from core.criteria.kolmogorov import run_kolmogorov
from core.distributions.families import get_family, scipy_dist
from core.distributions.fitting import fit_family
from core.domain.config import Config
from core.domain.criteria import CriteriaSettings
from core.domain.dataset import Dataset
from core.domain.distributions import ParameterEstimates
from core.enums import CriterionId, Decision, DistributionId


def test_kolmogorov_matches_scipy(
        sample_normal: Callable[..., np.ndarray]) -> None:
    """Статистика и p-value совпадают со scipy.stats.kstest."""
    values = sample_normal(150, 21)
    dataset = Dataset.from_values(values.tolist())
    family = get_family(DistributionId.NORMAL)
    estimates = fit_family(family, values, config=Config(seed=42))
    settings = CriteriaSettings(criteria=[CriterionId.KOLMOGOROV], alpha=0.05)

    result = run_kolmogorov(dataset, family, estimates, settings)
    reference = stats.kstest(values,
                             scipy_dist(DistributionId.NORMAL).cdf,
                             args=estimates.scipy_args)

    assert result.applicable is True
    assert result.statistic == pytest.approx(float(reference.statistic),
                                             rel=1e-9)
    assert result.p_value == pytest.approx(float(reference.pvalue), rel=1e-9)


def test_kolmogorov_warns_about_estimated_params(
        sample_normal: Callable[..., np.ndarray]) -> None:
    """При оценённых параметрах выдаётся предупреждение о смещении p-value."""
    values = sample_normal(100, 22)
    dataset = Dataset.from_values(values.tolist())
    family = get_family(DistributionId.NORMAL)
    estimates = fit_family(family, values, config=Config(seed=42))

    result = run_kolmogorov(
        dataset, family, estimates,
        CriteriaSettings(criteria=[CriterionId.KOLMOGOROV]))

    assert any("ks_pvalue_biased_estimated_params" in warning
               for warning in result.warnings)


def test_kolmogorov_not_applicable_for_discrete() -> None:
    """KS для дискретного закона неприменим и сопровождается предупреждением."""
    family = get_family(DistributionId.POISSON)
    dataset = Dataset.from_values([1.0, 2.0, 3.0, 4.0, 5.0, 6.0])
    estimates = ParameterEstimates(distribution=DistributionId.POISSON,
                                   params={
                                       "mu": 3.0,
                                       "loc": 0.0
                                   })

    result = run_kolmogorov(
        dataset, family, estimates,
        CriteriaSettings(criteria=[CriterionId.KOLMOGOROV]))

    assert result.applicable is False
    assert result.decision is Decision.NOT_APPLICABLE
    assert result.reason == "ks_discrete_not_applicable"
    assert any("ks_discrete_not_applicable" in warning
               for warning in result.warnings)


def test_kolmogorov_not_applicable_without_data() -> None:
    """Без данных критерий неприменим."""
    family = get_family(DistributionId.NORMAL)
    estimates = ParameterEstimates(distribution=DistributionId.NORMAL,
                                   params={
                                       "loc": 0.0,
                                       "scale": 1.0
                                   })

    result = run_kolmogorov(
        None, family, estimates,
        CriteriaSettings(criteria=[CriterionId.KOLMOGOROV]))

    assert result.applicable is False
    assert result.reason == "no_data"
