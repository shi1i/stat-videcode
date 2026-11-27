"""Сквозной сценарий: Poisson(λ=3) → выбран закон Пуассона, KS неприменим."""

from __future__ import annotations

from typing import Callable

import numpy as np

from core.enums import CriterionId, DistributionId, StageId
from core.pipeline.session import Session


def test_poisson_selected_and_ks_not_applicable(
    session_factory: Callable[..., Session], ) -> None:
    """Для дискретных данных выбирается закон Пуассона, KS помечен неприменимым."""
    values = np.random.default_rng(42).poisson(3.0, 500).astype(float).tolist()
    session = session_factory(values, discrete=True)
    session.run_until(StageId.S8)
    session.submit(
        StageId.S9,
        {
            "criteria": ["pearson", "kolmogorov", "romanovsky", "yastremsky"],
            "alpha": 0.05,
        },
    )
    session.run_until(StageId.S11)

    state = session.get_state()
    assert state.selected is DistributionId.POISSON

    results = state.criteria_results[DistributionId.POISSON]
    kolmogorov = next(item for item in results
                      if item.criterion is CriterionId.KOLMOGOROV)
    assert kolmogorov.applicable is False
    assert kolmogorov.reason == "ks_discrete_not_applicable"


def test_poisson_fit_recovers_lambda(
    session_factory: Callable[..., Session], ) -> None:
    """Оценка mu близка к истинному λ=3."""
    values = np.random.default_rng(42).poisson(3.0, 500).astype(float).tolist()
    session = session_factory(values, discrete=True)

    session.run_until(StageId.S5)

    state = session.get_state()
    estimate = state.estimates[DistributionId.POISSON]
    assert estimate.success is True
    assert abs(estimate.params["mu"] - 3.0) < 0.5
