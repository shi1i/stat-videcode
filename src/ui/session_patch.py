"""Патч конфига активной сессии: S0 + переигровка затронутых стадий.

Модуль опирается только на публичный контракт ``core.pipeline.Session``:

* ``session.config`` — действующий конфиг;
* ``session.state`` — состояние (``results``, ``stage_params``, ``current_stage``);
* ``session.rerun(StageId.S0, params, keep_downstream_if_compatible=True)``;
* ``session.run_until(stage_id)``.

Правила патча:

* сам S0 не перезагружается «с нуля» — он переигрывается с новым конфигом,
  поэтому ``state.config`` обновляется штатным путём через ``outputs``;
* S1 (загрузка данных) остаётся актуальной, если её входной хеш не изменился:
  ``keep_downstream_if_compatible=True`` инвалидирует только тех потомков,
  чей вход реально зависит от изменённых полей;
* принятые ранее пользовательские параметры стадий
  (``state.stage_params``, введённые через ``submit`` на CP) сохраняются,
  поэтому переигровка не требует повторного ввода;
* переигровка ограничена «фронтом» — последней стадией, которая уже
  выполнялась до патча. Незапущенные стадии патч не трогает.

Если после переигровки стадия снова упирается в CP (``AWAITING_INPUT``) или
падает (``FAILED``), это попадает в отчёт, а не глушится: UI сам решает,
показать ввод или ошибку.
"""

from __future__ import annotations

from typing import Any, Mapping, Protocol, Sequence

from core.domain.config import Config
from core.enums import StageId


class SessionLike(Protocol):
    """Минимум сессии, который нужен для патча конфига."""

    @property
    def config(self) -> Config:
        ...

    @property
    def state(self) -> Any:
        ...

    def rerun(
        self,
        stage_id: StageId,
        new_params: dict[str, Any] | None = None,
        keep_downstream_if_compatible: bool = False,
    ) -> Any:
        ...

    def run_until(self, stage_id: StageId) -> Sequence[Any]:
        ...


def supports_patch(session: Any) -> bool:
    """Проверяет, что объект сессии умеет ``rerun``/``run_until``.

    Args:
        session: объект, возвращённый фабрикой ``init_session``.

    Returns:
        bool: ``True``, если сессию можно патчить конфигом.
    """
    return (session is not None and hasattr(session, "rerun")
            and hasattr(session, "run_until")
            and hasattr(session, "config") and hasattr(session, "state"))


def _flatten(data: Mapping[str, Any],
             prefix: str = "") -> dict[str, Any]:
    """Разворачивает вложенный конфиг в плоские ключи ``section.field``.

    Args:
        data: словарь (обычно ``model_dump(mode="json")``).
        prefix: префикс пути для рекурсии.

    Returns:
        dict[str, Any]: плоская карта путей к значениям.
    """
    flat: dict[str, Any] = {}
    for key, value in data.items():
        path = f"{prefix}{key}"
        if isinstance(value, Mapping):
            flat.update(_flatten(value, f"{path}."))
        else:
            flat[path] = value
    return flat


def diff_config(old: Config, new: Config) -> dict[str, dict[str, Any]]:
    """Сравнивает два конфига и возвращает изменённые листья.

    Args:
        old: действующий конфиг сессии.
        new: конфиг из формы.

    Returns:
        dict[str, dict[str, Any]]: ``{путь: {"old": ..., "new": ...}}``.
    """
    before = _flatten(old.model_dump(mode="json"))
    after = _flatten(new.model_dump(mode="json"))
    changes: dict[str, dict[str, Any]] = {}
    for key in sorted(set(before) | set(after)):
        if before.get(key) != after.get(key):
            changes[key] = {"old": before.get(key), "new": after.get(key)}
    return changes


def changed_sections(changes: Mapping[str, Any]) -> list[str]:
    """Список затронутых секций конфига в порядке сортировки.

    Args:
        changes: результат :func:`diff_config`.

    Returns:
        list[str]: имена верхнеуровневых секций (``computation`` и т.п.).
    """
    return sorted({path.split(".", 1)[0] for path in changes})


def _status_name(value: Any) -> str:
    """Приводит статус стадии к нижнему регистру строки.

    Args:
        value: ``StageStatus``, строковый статус или результат со статусом.

    Returns:
        str: нормализованное имя статуса.
    """
    status = getattr(value, "status", value)
    return str(getattr(status, "value", status)).lower()


def _stage_name(stage_id: Any) -> str:
    """Возвращает строковое имя стадии для отчёта."""
    return str(getattr(stage_id, "value", stage_id))


def _stage_order(state: Any) -> tuple[StageId, ...]:
    """Порядок стадий, взятый из состояния (порядок вставки ``results``).

    Args:
        state: состояние сессии.

    Returns:
        tuple[StageId, ...]: стадии в порядке выполнения.
    """
    results = getattr(state, "results", None)
    if isinstance(results, Mapping) and results:
        try:
            return tuple(
                stage_id if isinstance(stage_id, StageId) else StageId(
                    stage_id) for stage_id in results)
        except ValueError:
            return tuple(StageId)
    return tuple(StageId)


def _executed_frontier(state: Any,
                       order: Sequence[StageId]) -> StageId | None:
    """Последняя стадия, которая уже выполнялась до патча.

    Служит границей переигровки: незапущенные стадии патч не инициирует.

    Args:
        state: состояние сессии.
        order: порядок стадий.

    Returns:
        StageId | None: граничная стадия либо ``None``, если ничего не выполнялось.
    """
    results = getattr(state, "results", None)
    if not isinstance(results, Mapping):
        return None
    frontier: StageId | None = None
    for stage_id in order:
        result = results.get(stage_id)
        if result is None:
            continue
        if _status_name(result) != "pending":
            frontier = stage_id
    return frontier


def _failure_text(result: Any) -> str:
    """Собирает читаемую причину отказа стадии.

    Args:
        result: результат стадии.

    Returns:
        str: сообщения ошибок либо описание статуса.
    """
    errors = getattr(result, "errors", ()) or ()
    messages = []
    for error in errors:
        message = getattr(error, "message", None) or str(error)
        messages.append(str(message))
    if messages:
        return "; ".join(messages)
    return f"стадия S0 завершилась со статусом {_status_name(result)}"


def _restore_stage_params(state: Any,
                          snapshot: Mapping[StageId, dict[str, Any]]) -> None:
    """Возвращает ранее принятые параметры стадий, если инвалидация их сняла.

    Пользовательский ввод на CP не должен теряться при переигровке: стадии
    пересчитываются с теми же параметрами, а не с дефолтами CP.

    Args:
        state: состояние сессии.
        snapshot: снимок ``stage_params`` до патча.
    """
    stored = getattr(state, "stage_params", None)
    if not isinstance(stored, dict):
        return
    for stage_id, params in snapshot.items():
        if _stage_name(stage_id) == StageId.S0.value:
            continue
        if not stored.get(stage_id):
            stored[stage_id] = dict(params)


def _collect_statuses(
    state: Any,
    order: Sequence[StageId],
) -> tuple[list[str], list[str], str | None]:
    """Собирает устаревшие/упавшие стадии и текущую ожидающую ввода.

    Args:
        state: состояние сессии.
        order: порядок стадий.

    Returns:
        tuple[list[str], list[str], str | None]: ``stale``, ``failed`` и id
        стадии, ожидающей ввода.
    """
    results = getattr(state, "results", None)
    stale: list[str] = []
    failed: list[str] = []
    if isinstance(results, Mapping):
        for stage_id in order:
            status = _status_name(results.get(stage_id))
            if status == "stale":
                stale.append(stage_id.value)
            elif status in ("failed", "error"):
                failed.append(stage_id.value)
    current = getattr(state, "current_stage", None)
    pending = getattr(current, "value", current)
    return stale, failed, (_stage_name(pending) if pending else None)


def _missed_changes(session: SessionLike,
                    changes: Mapping[str, Mapping[str, Any]]) -> list[str]:
    """Проверяет, что изменения реально дошли до ``session.config``.

    Нужна как страховка от несовпадения формы параметров S0 и ``Config``:
    молчаливый no-op хуже явной ошибки.

    Args:
        session: активная сессия.
        changes: результат :func:`diff_config`.

    Returns:
        list[str]: пути, которые не совпали с новым конфигом.
    """
    config = session.config
    if not isinstance(config, Config):
        return []
    applied = _flatten(config.model_dump(mode="json"))
    return [
        path for path, pair in changes.items()
        if applied.get(path) != pair.get("new")
    ]


def apply_config_patch(session: SessionLike, raw_json: str) -> dict[str, Any]:
    """Применяет конфиг через S0 и переигрывает затронутые стадии.

    Args:
        session: активная сессия (``Session`` или совместимый объект).
        raw_json: полный JSON конфига из форм UI.

    Returns:
        dict[str, Any]: отчёт ``{"ok", "error", "changes", "sections",
        "replayed", "invalidated", "failed", "pending"}``; при ``ok=False``
        в ``error`` лежит причина.

    Raises:
        ValueError: если JSON не проходит ``Config.from_json``.
    """
    config = Config.from_json(raw_json)
    changes = diff_config(session.config, config)
    report: dict[str, Any] = {
        "ok": True,
        "error": None,
        "changes": changes,
        "sections": changed_sections(changes),
        "replayed": [],
        "invalidated": [],
        "failed": [],
        "pending": None,
    }
    if not changes:
        return report

    state = session.state
    order = _stage_order(state)
    frontier = _executed_frontier(state, order)
    snapshot: dict[StageId, dict[str, Any]] = {
        stage_id: dict(params)
        for stage_id, params in (getattr(state, "stage_params", {}) or
                                 {}).items()
    }

    # S0 принимает полный конфиг: лишние поля отфильтрует сама сессия
    # (_filter_params), а неполный патч не перезаписал бы значения по умолчанию.
    result = session.rerun(
        StageId.S0,
        config.model_dump(mode="json"),
        keep_downstream_if_compatible=True,
    )
    report["replayed"] = [StageId.S0.value]
    if _status_name(result) != "done":
        report["ok"] = False
        report["error"] = _failure_text(result)
        _restore_stage_params(state, snapshot)
        return report

    _restore_stage_params(state, snapshot)

    missed = _missed_changes(session, changes)
    if missed:
        report["ok"] = False
        report["error"] = ("S0 не перенёс изменения в конфиг сессии: " +
                           ", ".join(missed))
        return report

    if frontier is not None:
        produced = session.run_until(frontier)
        for item in produced:
            stage_id = getattr(item, "stage_id", None)
            if stage_id is None:
                continue
            name = getattr(stage_id, "value", str(stage_id))
            if name not in report["replayed"]:
                report["replayed"].append(name)

    stale, failed, pending = _collect_statuses(state, order)
    report["invalidated"] = stale
    report["failed"] = failed
    report["pending"] = pending
    return report


__all__ = [
    "SessionLike",
    "apply_config_patch",
    "changed_sections",
    "diff_config",
    "supports_patch",
]
