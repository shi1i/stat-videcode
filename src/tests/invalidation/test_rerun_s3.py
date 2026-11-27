"""Переигрывание S3 (разбиение): инвалидирует всю ветку гипотез."""

from __future__ import annotations

from typing import Callable

from core.enums import StageId, StageStatus
from core.pipeline.session import Session


def test_rerun_s3_invalidates_s4_to_s11(
    completed_session: Session,
    outputs_snapshot: Callable[[Session], dict[str, str]],
) -> None:
    """S4–S11 → STALE, S0–S2 сохраняют outputs."""
    before = outputs_snapshot(completed_session)

    result = completed_session.rerun(StageId.S3, {"binning_rule": "sturges"})

    assert result.status is StageStatus.DONE
    for stage_id in (StageId.S4, StageId.S5, StageId.S6, StageId.S7,
                     StageId.S8, StageId.S9, StageId.S10, StageId.S11):
        assert completed_session.status(
            stage_id) is StageStatus.STALE, stage_id

    after = outputs_snapshot(completed_session)
    for stage_id in (StageId.S0, StageId.S1, StageId.S2):
        assert after[stage_id.value] == before[stage_id.value], stage_id


def test_rerun_s3_rebuilds_histogram(completed_session: Session) -> None:
    """После переигрывания S3 гистограмма пересчитана и counts суммируются в n."""
    completed_session.rerun(StageId.S3, {"binning_rule": "scott"})

    state = completed_session.get_state()
    assert state.histogram is not None
    assert sum(state.histogram.counts) == state.dataset.n
