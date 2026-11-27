"""История ревизий: рост при повторных переигрываниях и монотонность счётчика."""

from __future__ import annotations

from core.enums import StageId, StageStatus
from core.pipeline.session import Session


def test_multiple_reruns_grow_history(completed_session: Session) -> None:
    """Каждый rerun(S9) добавляет ревизии, счётчик ревизий монотонно растёт."""
    baseline = len(completed_session.get_state().revisions(StageId.S9))
    counter_before = completed_session.get_state().revision_counter

    sizes: list[int] = []
    counters: list[int] = []
    for _ in range(3):
        completed_session.rerun(StageId.S9)
        state = completed_session.get_state()
        sizes.append(len(state.revisions(StageId.S9)))
        counters.append(state.revision_counter)

    assert sizes[0] > baseline
    assert sizes == sorted(sizes)
    assert counters == sorted(counters)
    assert counters[-1] > counter_before


def test_history_contains_done_and_stale(completed_session: Session) -> None:
    """В истории S9 присутствуют и DONE, и STALE, последняя ревизия — DONE."""
    completed_session.rerun(StageId.S9)

    revisions = completed_session.get_state().revisions(StageId.S9)
    statuses = [item.status for item in revisions]

    assert StageStatus.DONE in statuses
    assert StageStatus.STALE in statuses
    assert revisions[-1].status is StageStatus.DONE
    numbers = [item.revision for item in revisions]
    assert numbers == sorted(numbers)
    assert len(set(numbers)) == len(numbers)


def test_stale_revisions_have_empty_outputs(
        completed_session: Session) -> None:
    """Ревизии STALE сохраняют историю, но их outputs очищены."""
    completed_session.rerun(StageId.S9)

    revisions = completed_session.get_state().revisions(StageId.S9)
    stale = [item for item in revisions if item.status is StageStatus.STALE]

    assert stale
    assert all(item.outputs == {} for item in stale)
