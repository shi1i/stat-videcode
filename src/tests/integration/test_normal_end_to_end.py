"""Сквозной сценарий: Normal(0, 1) → выбран нормальный закон."""

from __future__ import annotations

from typing import Callable

import numpy as np

from core.enums import DistributionId, StageId, StageStatus
from core.pipeline.session import Session


def test_normal_selected_as_best(
    session_factory: Callable[..., Session], ) -> None:
    """На выборке из Normal(0, 1) лучшим оказывается нормальный закон."""
    values = np.random.default_rng(42).normal(0.0, 1.0, 500).tolist()
    session = session_factory(values)

    session.run_until(StageId.S11)

    state = session.get_state()
    assert state.selected is DistributionId.NORMAL
    assert session.status(StageId.S10) is StageStatus.DONE


def test_normal_all_stages_done(
    session_factory: Callable[..., Session], ) -> None:
    """Все стадии конвейера завершаются без ошибок."""
    values = np.random.default_rng(42).normal(0.0, 1.0, 500).tolist()
    session = session_factory(values)

    session.run_until(StageId.S11)

    for stage_id in StageId:
        assert session.status(stage_id) is StageStatus.DONE, stage_id
