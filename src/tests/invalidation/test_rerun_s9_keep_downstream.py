"""Переиспользование downstream при неизменных входах (keep_downstream_if_compatible)."""

from __future__ import annotations

from core.enums import StageId, StageStatus
from core.pipeline.session import Session


def test_rerun_s9_unchanged_reuses_downstream(
        completed_session: Session) -> None:
    """При неизменных параметрах S10–S11 остаются DONE с теми же outputs."""
    state = completed_session.get_state()
    comparison_before = state.comparison.model_dump_json(
    ) if state.comparison else None
    report_before = dict(state.report)
    hash_before = state.results[StageId.S10].input_hash

    result = completed_session.rerun(StageId.S9,
                                     keep_downstream_if_compatible=True)

    assert result.status is StageStatus.DONE
    for stage_id in (StageId.S10, StageId.S11):
        assert completed_session.status(stage_id) is StageStatus.DONE, stage_id

    state_after = completed_session.get_state()
    assert state_after.results[StageId.S10].input_hash == hash_before
    assert state_after.comparison is not None
    assert state_after.comparison.model_dump_json() == comparison_before
    assert dict(state_after.report) == report_before


def test_rerun_s9_changed_alpha_invalidates_downstream(
    completed_session: Session, ) -> None:
    """Изменение α инвалидирует S10–S11, но S0–S8 сохраняются."""
    state = completed_session.get_state()
    hash_before = state.results[StageId.S10].input_hash

    result = completed_session.rerun(StageId.S9, {"alpha": 0.01},
                                     keep_downstream_if_compatible=True)

    assert result.status is StageStatus.DONE
    for stage_id in (StageId.S10, StageId.S11):
        assert completed_session.status(
            stage_id) is StageStatus.STALE, stage_id

    state_after = completed_session.get_state()
    assert state_after.criteria_settings is not None
    assert state_after.criteria_settings.alpha == 0.01
    assert state_after.results[StageId.S10].input_hash != hash_before

    for stage_id in (StageId.S0, StageId.S1, StageId.S2, StageId.S3,
                     StageId.S4, StageId.S5, StageId.S6, StageId.S7,
                     StageId.S8):
        assert completed_session.status(stage_id) is StageStatus.DONE, stage_id
