"""Общие свойства переигрывания: upstream не меняется, downstream-хэши согласованы."""

from __future__ import annotations

import pytest

from core.enums import StageId, StageStatus
from core.pipeline.graph import downstream, upstream
from core.pipeline.session import Session

RERUNNABLE = (
    StageId.S1,
    StageId.S2,
    StageId.S3,
    StageId.S5,
    StageId.S6,
    StageId.S7,
    StageId.S8,
    StageId.S9,
)


@pytest.mark.parametrize("stage_id", RERUNNABLE)
def test_rerun_keeps_upstream_untouched(
    completed_session: Session,
    stage_id: StageId,
) -> None:
    """rerun(stage) не меняет результаты предков и устаревает всех потомков."""
    state_before = completed_session.get_state()
    before = {
        item.value: state_before.results[item].model_dump_json()
        for item in upstream(stage_id)
    }

    result = completed_session.rerun(stage_id)

    assert result.status is StageStatus.DONE
    state_after = completed_session.get_state()
    for item in upstream(stage_id):
        assert state_after.results[item].model_dump_json() == before[
            item.value], item
    for item in downstream(stage_id):
        assert completed_session.status(item) is StageStatus.STALE, item


def test_input_hash_stable_when_inputs_unchanged(
        completed_session: Session) -> None:
    """keep_downstream при неизменных входах не меняет input_hash потомков."""
    state_before = completed_session.get_state()
    hashes_before = {
        item: state_before.results[item].input_hash
        for item in downstream(StageId.S9)
    }

    completed_session.rerun(StageId.S9, keep_downstream_if_compatible=True)

    state_after = completed_session.get_state()
    for item, value in hashes_before.items():
        assert state_after.results[item].input_hash == value, item


def test_input_hash_changes_when_alpha_changes(
        completed_session: Session) -> None:
    """Изменение α меняет input_hash S10 (и устаревает S11)."""
    state_before = completed_session.get_state()
    s10_before = state_before.results[StageId.S10].input_hash

    completed_session.rerun(StageId.S9, {"alpha": 0.01},
                            keep_downstream_if_compatible=True)

    state_after = completed_session.get_state()
    assert state_after.results[StageId.S10].input_hash != s10_before
    assert completed_session.status(StageId.S11) is StageStatus.STALE


def test_invalidate_marks_branch_stale(completed_session: Session) -> None:
    """Ручная инвалидация помечает ветку STALE без перезапуска."""
    affected = completed_session.invalidate(StageId.S6)

    assert StageId.S6 in affected
    assert StageId.S11 in affected
    assert completed_session.status(StageId.S6) is StageStatus.STALE
    assert completed_session.status(StageId.S5) is StageStatus.DONE
