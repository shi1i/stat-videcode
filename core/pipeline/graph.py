"""Граф стадий: зависимости, порядок выполнения, транзитивные замыкания."""

from __future__ import annotations

import logging
from collections import deque
from typing import Iterable

from core.enums import StageId, StageStatus

logger = logging.getLogger(__name__)

#: Зависимости стадий (S8 зависит от S7 и S3 — интервалы S3 участвуют в частотах S8).
DEPENDENCIES: dict[StageId, frozenset[StageId]] = {
    StageId.S0: frozenset(),
    StageId.S1: frozenset({StageId.S0}),
    StageId.S2: frozenset({StageId.S1}),
    StageId.S3: frozenset({StageId.S2}),
    StageId.S4: frozenset({StageId.S3}),
    StageId.S5: frozenset({StageId.S4}),
    StageId.S6: frozenset({StageId.S5}),
    StageId.S7: frozenset({StageId.S6}),
    StageId.S8: frozenset({StageId.S7, StageId.S3}),
    StageId.S9: frozenset({StageId.S8}),
    StageId.S10: frozenset({StageId.S9}),
    StageId.S11: frozenset({StageId.S10}),
}

#: Линейный порядок выполнения стадий.
ORDER: tuple[StageId, ...] = (
    StageId.S0,
    StageId.S1,
    StageId.S2,
    StageId.S3,
    StageId.S4,
    StageId.S5,
    StageId.S6,
    StageId.S7,
    StageId.S8,
    StageId.S9,
    StageId.S10,
    StageId.S11,
)

_DEPENDENTS: dict[StageId, frozenset[StageId]] = {
    stage_id: frozenset()
    for stage_id in ORDER
}
for _stage_id, _deps in DEPENDENCIES.items():
    for _dep in _deps:
        _DEPENDENTS[_dep] = _DEPENDENTS[_dep] | {_stage_id}


def _closure(start: StageId,
             edges: dict[StageId, frozenset[StageId]]) -> frozenset[StageId]:
    """Обходит граф в ширину и собирает транзитивное замыкание.

    Args:
        start: стартовая стадия.
        edges: карта «стадия → непосредственные соседи».

    Returns:
        frozenset[StageId]: все достижимые стадии без самой стартовой.
    """
    seen: set[StageId] = set()
    queue: deque[StageId] = deque(edges.get(start, frozenset()))
    while queue:
        current = queue.popleft()
        if current in seen or current is start:
            continue
        seen.add(current)
        queue.extend(edges.get(current, frozenset()))
    return frozenset(seen)


def upstream(stage_id: StageId,
             *,
             include_self: bool = False) -> frozenset[StageId]:
    """Возвращает транзитивное замыкание предков стадии.

    Args:
        stage_id: идентификатор стадии.
        include_self: включить ли саму стадию в результат.

    Returns:
        frozenset[StageId]: все предки (и, опционально, сама стадия).

    Raises:
        KeyError: если стадия отсутствует в графе.
    """
    if stage_id not in DEPENDENCIES:
        raise KeyError(f"стадия {stage_id!r} отсутствует в графе зависимостей")
    result = _closure(stage_id, DEPENDENCIES)
    return result | {stage_id} if include_self else result


def downstream(stage_id: StageId,
               *,
               include_self: bool = False) -> frozenset[StageId]:
    """Возвращает транзитивное замыкание потомков стадии.

    Args:
        stage_id: идентификатор стадии.
        include_self: включить ли саму стадию в результат.

    Returns:
        frozenset[StageId]: все потомки (и, опционально, сама стадия).

    Raises:
        KeyError: если стадия отсутствует в графе.
    """
    if stage_id not in _DEPENDENTS:
        raise KeyError(f"стадия {stage_id!r} отсутствует в графе зависимостей")
    result = _closure(stage_id, _DEPENDENTS)
    return result | {stage_id} if include_self else result


def next_stage(stage_id: StageId) -> StageId | None:
    """Возвращает следующую стадию линейного порядка.

    Args:
        stage_id: идентификатор текущей стадии.

    Returns:
        StageId | None: следующая стадия либо ``None`` для последней.
    """
    try:
        position = ORDER.index(stage_id)
    except ValueError:
        return None
    return ORDER[position + 1] if position + 1 < len(ORDER) else None


def initial_statuses() -> dict[StageId, StageStatus]:
    """Строит стартовые статусы стадий новой сессии.

    Returns:
        dict[StageId, StageStatus]: ``S0`` → ``READY``, остальные → ``PENDING``.
    """
    statuses = {stage_id: StageStatus.PENDING for stage_id in ORDER}
    statuses[StageId.S0] = StageStatus.READY
    return statuses


def _validate_graph() -> None:
    """Проверяет инварианты графа при импорте модуля.

    Raises:
        ValueError: если нарушен порядок, полнота или ацикличность графа.
    """
    if set(DEPENDENCIES) != set(ORDER) or len(ORDER) != len(DEPENDENCIES):
        raise ValueError("DEPENDENCIES и ORDER описывают разные наборы стадий")
    if set(ORDER) != set(StageId):
        raise ValueError(
            "ORDER должен содержать все стадии StageId ровно по одному разу")
    for stage_id in ORDER:
        for dependency in DEPENDENCIES[stage_id]:
            if ORDER.index(dependency) >= ORDER.index(stage_id):
                raise ValueError(
                    f"зависимость {dependency!r} должна идти раньше {stage_id!r}"
                )
    for stage_id in ORDER:
        if stage_id in upstream(stage_id):
            raise ValueError(
                f"обнаружен цикл в графе зависимостей вокруг {stage_id!r}")


_validate_graph()

__all__ = [
    "DEPENDENCIES",
    "ORDER",
    "downstream",
    "initial_statuses",
    "next_stage",
    "upstream",
]
