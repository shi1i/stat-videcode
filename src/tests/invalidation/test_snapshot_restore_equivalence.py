"""Снимок и восстановление сессии эквивалентны исходному состоянию."""

from __future__ import annotations

from core.pipeline.session import Session


def test_snapshot_restore_round_trip(completed_session: Session) -> None:
    """get_state() после restore совпадает с исходным, включая историю и счётчик ревизий."""
    snapshot = completed_session.snapshot()

    restored = Session.restore(snapshot)

    assert restored.get_state().model_dump() == completed_session.get_state(
    ).model_dump()
    assert restored.snapshot() == snapshot


def test_restore_preserves_history_and_counter(
        completed_session: Session) -> None:
    """История ревизий и revision_counter переносятся без потерь."""
    completed_session.rerun(
        StageId.S5) if False else None  # noqa: SIM210 - явная точка внимания
    original = completed_session.get_state()

    restored = Session.restore(completed_session.snapshot()).get_state()

    assert restored.revision_counter == original.revision_counter
    assert set(restored.history) == set(original.history)
    for stage_id, revisions in original.history.items():
        assert [item.revision for item in restored.history[stage_id]
                ] == [item.revision for item in revisions]
        assert [item.status for item in restored.history[stage_id]
                ] == [item.status for item in revisions]
