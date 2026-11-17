"""Auto-режим: прогон до S11 без остановок на контрольных точках."""

from __future__ import annotations

from typing import Callable

import numpy as np

from core.enums import StageId, StageStatus
from core.pipeline.session import Session


def test_run_until_s11_without_stops(
    session_factory: Callable[..., Session], ) -> None:
    """В auto-режиме run_until(S11) не останавливается на CP."""
    values = np.random.default_rng(7).normal(0.0, 1.0, 200).tolist()
    session = session_factory(values)

    results = session.run_until(StageId.S11)

    statuses = {result.status for result in results}
    assert StageStatus.AWAITING_INPUT not in statuses
    assert session.status(StageId.S11) is StageStatus.DONE
    assert session.pending_control_point() is None


def test_control_points_available_for_inspection(
    session_factory: Callable[..., Session], ) -> None:
    """Описания CP доступны после прогона (артефакты для UI)."""
    values = np.random.default_rng(7).normal(0.0, 1.0, 200).tolist()
    session = session_factory(values)
    session.run_until(StageId.S11)

    state = session.get_state()
    for stage_id in (StageId.S0, StageId.S3, StageId.S4, StageId.S5,
                     StageId.S10):
        control_point = session.control_point(stage_id)
        assert control_point is not None, stage_id
        assert control_point.stage_id is stage_id
        assert control_point.title

    result = state.results[StageId.S4]
    assert result.control_point is not None
    assert result.control_point.stage_id is StageId.S4
