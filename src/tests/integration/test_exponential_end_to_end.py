"""Сквозной сценарий: Exponential(λ=2) → выбран показательный закон."""

from __future__ import annotations

from typing import Callable

import numpy as np

from core.enums import DistributionId, StageId
from core.pipeline.session import Session


def test_exponential_selected_as_best(
    session_factory: Callable[..., Session], ) -> None:
    """На выборке из Exponential(λ=2) лучшим оказывается показательный закон."""
    values = np.random.default_rng(42).exponential(1.0 / 2.0, 500).tolist()
    session = session_factory(values)

    session.run_until(StageId.S11)

    state = session.get_state()
    assert state.selected is DistributionId.EXPONENTIAL
    estimate = state.estimates[DistributionId.EXPONENTIAL]
    assert estimate.success is True
    assert estimate.params["scale"] > 0.0
