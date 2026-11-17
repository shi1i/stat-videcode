"""Переигрывание S5: downstream устаревает, upstream сохраняется."""

from __future__ import annotations

from typing import Callable

from core.enums import StageId, StageStatus
from core.pipeline.session import Session


def test_rerun_s5_invalidates_downstream(
    completed_session: Session,
    outputs_snapshot: Callable[[Session], dict[str, str]],
) -> None:
    """S6–S11 → STALE, S0–S4 остаются DONE с прежними outputs."""
    before = outputs_snapshot(completed_session)

    result = completed_session.rerun(StageId.S5)

    assert result.stage_id is StageId.S5
    assert result.status is StageStatus.DONE

    for stage_id in (StageId.S6, StageId.S7, StageId.S8, StageId.S9,
                     StageId.S10, StageId.S11):
        assert completed_session.status(
            stage_id) is StageStatus.STALE, stage_id

    after = outputs_snapshot(completed_session)
    for stage_id in (StageId.S0, StageId.S1, StageId.S2, StageId.S3,
                     StageId.S4):
        assert after[stage_id.value] == before[stage_id.value], stage_id


def test_rerun_s5_keeps_revision_history(completed_session: Session, ) -> None:
    """В истории S5 накапливаются ревизии DONE → STALE → DONE."""
    completed_session.rerun(StageId.S5)

    revisions = completed_session.get_state().revisions(StageId.S5)

    assert len(revisions) >= 3
    statuses = [item.status for item in revisions]
    assert StageStatus.DONE in statuses
    assert StageStatus.STALE in statuses
    assert revisions[-1].status is StageStatus.DONE
    assert revisions == sorted(revisions, key=lambda item: item.revision)
