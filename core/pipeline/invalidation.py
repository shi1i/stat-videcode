from ttt.core.domain.session import SessionState
from ttt.core.enums import StageId


def invalidate_from(state: SessionState,
                    stage_id: StageId) -> frozenset[StageId]:
    """Помечает StageId и всех потомков как STALE, очищает outputs, пишет ревизию в историю."""


def reset_stale(state: SessionState) -> frozenset[StageId]:
    """STALE → PENDING (вызывается перед прогоном)."""


def can_reuse(state: SessionState, stage_id: StageId,
              new_input_hash: str) -> bool:
    """True, если downstream можно переиспользовать: статус DONE и input_hash совпал."""


def invalidate_incompatible(state: SessionState, stage_id: StageId,
                            new_input_hash: str) -> frozenset[StageId]:
    """Инвалидирует только тех потомков, чей пересчитанный input_hash изменился."""
