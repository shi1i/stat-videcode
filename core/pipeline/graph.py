from ttt.core.enums import StageId, StageStatus

DEPENDENCIES: dict[StageId, frozenset[StageId]]
ORDER: tuple[StageId, ...]  # S0..S11


def upstream(stage_id: StageId,
             *,
             include_self: bool = False) -> frozenset[StageId]:
    """Транзитивное замыкание предков."""


def downstream(stage_id: StageId,
               *,
               include_self: bool = False) -> frozenset[StageId]:
    """Транзитивное замыкание потомков."""


def next_stage(stage_id: StageId) -> StageId | None:
    ...


def initial_statuses() -> dict[StageId, StageStatus]:
    """S0 → READY, остальные → PENDING."""
