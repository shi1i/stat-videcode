"""Сквозной сценарий: Gamma(shape=2, scale=1) → выбран гамма-закон."""

from __future__ import annotations

from typing import Callable

import numpy as np

from core.enums import DistributionId, StageId
from core.pipeline.session import Session


def test_gamma_selected_as_best(
    session_factory: Callable[..., Session], ) -> None:
    """На выборке из Gamma(2, 1) лучшим оказывается гамма-распределение."""
    values = np.random.default_rng(42).gamma(2.0, 1.0, 500).tolist()
    session = session_factory(values)

    session.run_until(StageId.S11)

    state = session.get_state()
    assert state.selected is DistributionId.GAMMA
    estimate = state.estimates[DistributionId.GAMMA]
    assert estimate.success is True
