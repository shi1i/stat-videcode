"""Инвалидация стадий и переиспользование downstream по ``input_hash``.

Реализует семантику §5 CONTRACT.md: при переигрывании стадии она сама и все её
потомки помечаются ``STALE`` (``outputs`` очищаются, прежние ревизии остаются
в ``history``), а при ``keep_downstream_if_compatible`` потомки сохраняются, если
их ``input_hash`` не изменился.
"""

from __future__ import annotations

import logging

from core.domain.results import StageResult
from core.domain.session import SessionState
from core.enums import StageId, StageStatus
from core.pipeline.graph import DEPENDENCIES, ORDER, downstream
from core.pipeline.hashing import compute_input_hash, compute_params_hash

logger = logging.getLogger(__name__)


def _next_revision(state: SessionState) -> int:
    """Возвращает следующий номер ревизии.

    Args:
        state: состояние сессии.

    Returns:
        int: ``revision_counter + 1``.
    """
    return int(state.revision_counter) + 1


def _payload_digest(state: SessionState, stage_id: StageId) -> str | None:
    """Возвращает дайджест внешних данных стадии.

    Args:
        state: состояние сессии.
        stage_id: идентификатор стадии.

    Returns:
        str | None: дайджест набора данных для ``S1``, иначе ``None``.
    """
    if stage_id is not StageId.S1:
        return None
    dataset = state.dataset
    if dataset is None:
        return None
    return compute_params_hash({"dataset": dataset.model_dump(mode="json")})


def _expected_input_hash(
    state: SessionState,
    stage_id: StageId,
    params: object,
    *,
    hashes: dict[StageId, str] | None = None,
) -> str:
    """Считает ожидаемый ``input_hash`` стадии по текущему состоянию.

    Args:
        state: состояние сессии.
        stage_id: идентификатор стадии.
        params: параметры стадии (``BaseModel``, словарь или ``None``).
        hashes: подменённые хэши стадий (используется при каскадном пересчёте).

    Returns:
        str: sha256 входов стадии.
    """
    upstream_hashes: dict[StageId, str] = {}
    for dependency in sorted(DEPENDENCIES[stage_id],
                             key=lambda item: item.order):
        if hashes is not None and dependency in hashes:
            upstream_hashes[dependency] = hashes[dependency]
            continue
        result = state.result(dependency)
        upstream_hashes[
            dependency] = result.input_hash if result is not None else ""
    return compute_input_hash(stage_id, params, upstream_hashes,
                              _payload_digest(state, stage_id))


def _refresh_current_stage(state: SessionState) -> None:
    """Пересчитывает ``current_stage`` по фактическим статусам стадий.

    Args:
        state: состояние сессии (мутируется).
    """
    for stage_id in ORDER:
        result = state.result(stage_id)
        if result is not None and result.status in (StageStatus.AWAITING_INPUT,
                                                    StageStatus.FAILED):
            state.current_stage = stage_id
            return
    state.current_stage = None


def _mark_stale(
        state: SessionState,
        stage_ids: frozenset[StageId] | set[StageId]) -> frozenset[StageId]:
    touched: set[StageId] = set()
    for stage_id in ORDER:
        if stage_id not in stage_ids:
            continue
        current = state.result(stage_id)
        if current is None or current.status is StageStatus.PENDING:
            state.results[stage_id] = StageResult(
                stage_id=stage_id,
                status=StageStatus.STALE,
                revision=state.revision_counter,
            )
            touched.add(stage_id)
            continue
        if current.status is StageStatus.STALE and not current.outputs:
            continue
        stale = current.model_copy(
            update={
                "status": StageStatus.STALE,
                "outputs": {},
                "revision": _next_revision(state),
            })
        state.set_result(stale)
        touched.add(stage_id)
    _refresh_current_stage(state)
    logger.debug("инвалидированы стадии: %s",
                 sorted(item.value for item in touched))
    return frozenset(touched)


def invalidate_from(state: SessionState,
                    stage_id: StageId) -> frozenset[StageId]:
    """Помечает стадию и всех её потомков как ``STALE``, очищая ``outputs``.

    Args:
        state: состояние сессии (мутируется).
        stage_id: стадия, с которой начинается инвалидация.

    Returns:
        frozenset[StageId]: инвалидированные стадии (включая саму ``stage_id``).
    """
    affected = downstream(stage_id, include_self=True)
    logger.debug("invalidate_from(%s): замыкание %d стадий", stage_id,
                 len(affected))
    return _mark_stale(state, affected)


def reset_stale(state: SessionState) -> frozenset[StageId]:
    """Переводит ``STALE``-стадии обратно в ``PENDING`` перед прогоном.

    История ревизий не изменяется.

    Args:
        state: состояние сессии (мутируется).

    Returns:
        frozenset[StageId]: стадии, вернувшиеся в ``PENDING``.
    """
    reset: set[StageId] = set()
    for stage_id in ORDER:
        current = state.result(stage_id)
        if current is None or current.status is not StageStatus.STALE:
            continue
        state.results[stage_id] = current.model_copy(
            update={"status": StageStatus.PENDING})
        reset.add(stage_id)
    if reset:
        _refresh_current_stage(state)
        logger.debug("сброшены из STALE в PENDING: %s",
                     sorted(item.value for item in reset))
    return frozenset(reset)


def can_reuse(state: SessionState, stage_id: StageId,
              new_input_hash: str) -> bool:
    """Проверяет, можно ли переиспользовать результат стадии.

    Переиспользование возможно, если стадия в статусе ``DONE`` и её ``input_hash``
    совпадает с пересчитанным хэшем входов.

    Args:
        state: состояние сессии (только читается).
        stage_id: идентификатор стадии.
        new_input_hash: пересчитанный хэш входов стадии.

    Returns:
        bool: ``True``, если результат актуален и может быть сохранён.
    """
    result = state.result(stage_id)
    if result is None or result.status is not StageStatus.DONE:
        return False
    if not result.input_hash or not new_input_hash:
        return False
    reusable = result.input_hash == new_input_hash
    logger.debug("can_reuse(%s) = %s", stage_id, reusable)
    return reusable


def invalidate_incompatible(
    state: SessionState,
    stage_id: StageId,
    new_input_hash: str,
) -> frozenset[StageId]:
    """Инвалидирует только тех потомков, чей пересчитанный ``input_hash`` изменился.

    Хэши пересчитываются в топологическом порядке: изменение ``input_hash`` стадии
    каскадно влияет на её потомков. Параметры потомка берутся из его последнего
    результата (``StageResult.params``), а не из ``stage_params``: стадии, выполненные
    авто-прогоном, в ``stage_params`` не попадают, и сравнение с ``{}`` ложно
    помечало бы их устаревшими.

    Args:
        state: состояние сессии (мутируется).
        stage_id: стадия, с которой начинается проверка.
        new_input_hash: новый хэш входов самой стадии.

    Returns:
        frozenset[StageId]: инвалидированные потомки (без самой ``stage_id``).
    """
    hashes: dict[StageId, str] = {}
    for order_stage in ORDER:
        existing = state.result(order_stage)
        hashes[
            order_stage] = existing.input_hash if existing is not None else ""
    hashes[stage_id] = new_input_hash

    scope = downstream(stage_id)
    affected: set[StageId] = set()

    for order_stage in ORDER:
        if order_stage is stage_id or order_stage not in scope:
            continue
        current = state.result(order_stage)
        if current is None or current.status is not StageStatus.DONE:
            hashes[
                order_stage] = current.input_hash if current is not None else ""
            continue

        # BUG C: параметры, которыми реально считался сохранённый input_hash.
        params = dict(
            current.params) if current.params else state.stage_params_of(
                order_stage)
        expected = _expected_input_hash(state,
                                        order_stage,
                                        params,
                                        hashes=hashes)

        logger.debug(
            "invalidate_incompatible: %s current=%s expected=%s equal=%s",
            order_stage.value,
            (current.input_hash or "")[:8],
            expected[:8],
            current.input_hash == expected,
        )

        if current.input_hash and current.input_hash == expected:
            hashes[order_stage] = expected
            continue

        affected |= set(_mark_stale(state, {order_stage}))

        # BUG A (вариант A1): STALE должен нести актуальный input_hash,
        # иначе «изменилось ли?» невозможно проверить по результату.
        marked = state.result(order_stage)
        if marked is not None:
            state.results[order_stage] = marked.model_copy(
                update={"input_hash": expected})

        # BUG B: каскад должен видеть новый хэш потомка, а не "".
        hashes[order_stage] = expected

    logger.debug(
        "invalidate_incompatible(%s): инвалидировано %d потомков",
        stage_id,
        len(affected),
    )
    return frozenset(affected)


__all__ = [
    "can_reuse", "invalidate_from", "invalidate_incompatible", "reset_stale"
]
