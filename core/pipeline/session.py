"""Сессия — владелец состояния и оркестратор стадий (семантика §5 CONTRACT.md)."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Mapping, Sequence

from pydantic import BaseModel, ValidationError

from core.domain.config import Config
from core.domain.control import ControlPoint
from core.domain.results import StageError, StageResult
from core.domain.session import SessionState
from core.enums import ReportFormat, StageId, StageStatus
from core.errors import CoreError, StageExecutionError, errors_from_pydantic
from core.pipeline import graph
from core.pipeline.hashing import compute_params_hash
from core.pipeline.invalidation import (
    _expected_input_hash,
    _next_revision,
    _refresh_current_stage,
    invalidate_from,
    invalidate_incompatible,
    reset_stale,
)
from core.pipeline.registry import get_spec

logger = logging.getLogger(__name__)

#: Стадии, делящие одну CP (CP5) и общую модель параметров.
_SHARED_CONTROL_POINT: dict[StageId, StageId] = {
    StageId.S5: StageId.S9,
    StageId.S9: StageId.S5
}

#: Какие ключи ``StageResult.outputs`` переносятся в поля состояния.
_OUTPUT_FIELDS: dict[StageId, dict[str, str]] = {
    StageId.S0: {
        "config": "config"
    },
    StageId.S1: {
        "dataset": "dataset",
        "context": "context",
        "validation": "validation"
    },
    StageId.S2: {
        "variation": "variation"
    },
    StageId.S3: {
        "edf": "edf",
        "histogram": "histogram"
    },
    StageId.S4: {
        "hypothesis": "hypothesis"
    },
    StageId.S5: {
        "estimates": "estimates"
    },
    StageId.S6: {
        "cdf": "cdf"
    },
    StageId.S7: {
        "probs": "probs"
    },
    StageId.S8: {
        "freqs": "freqs"
    },
    StageId.S9: {
        "results": "criteria_results"
    },
    StageId.S10: {
        "comparison": "comparison",
        "selected": "selected",
        "rationale": "rationale"
    },
    StageId.S11: {
        "report": "report"
    },
}

_TERMINAL_BLOCKING: tuple[StageStatus, ...] = (StageStatus.AWAITING_INPUT,
                                               StageStatus.FAILED)


def _build_initial_state(config: Config) -> SessionState:
    """Создаёт состояние новой сессии со стартовыми статусами стадий.

    Args:
        config: конфигурация сессии.

    Returns:
        SessionState: состояние с заполненными ``results`` и стартовыми статусами.
    """
    state = SessionState(config=config)
    for stage_id, status in graph.initial_statuses().items():
        state.results[stage_id] = StageResult(stage_id=stage_id, status=status)
    logger.debug("создана сессия %s", state.session_id)
    return state


def _filter_params(
    model: type[BaseModel],
    payload: Mapping[str, Any],
    *,
    stage_id: StageId,
) -> tuple[dict[str, Any], list[str]]:
    """Оставляет в payload только поля модели параметров стадии (§5.17).

    Общие CP5 (S5 + S9) и CP6 (S10 + S11) отдают поля, которых нет в ``SNParams``
    конкретной стадии, а модели объявлены с ``extra="forbid"``. Фильтр снимает
    ложные ``ValidationError``; реальная валидация значений остаётся за pydantic.

    Args:
        model: модель параметров стадии.
        payload: «сырые» параметры из CP или состояния.
        stage_id: идентификатор стадии (для лога).

    Returns:
        tuple[dict[str, Any], list[str]]: отфильтрованный payload и отсортированный
        список отброшенных полей.
    """
    allowed = set(model.model_fields)
    filtered: dict[str, Any] = {}
    dropped: list[str] = []
    for key, value in payload.items():
        if key in allowed:
            filtered[key] = value
        else:
            dropped.append(key)
    dropped.sort()
    if dropped:
        logger.debug("стадия %s: отброшены поля вне %s: %s", stage_id,
                     model.__name__, dropped)
    return filtered, dropped


def _ignored_warnings(config: Config, dropped: Sequence[str]) -> list[str]:
    """Готовит предупреждение об отброшенных полях (§5.17).

    Args:
        config: конфигурация сессии (источник ``strict_input``).
        dropped: отброшенные фильтром имена полей.

    Returns:
        list[str]: одно предупреждение ``ignored_fields: [...]`` или пустой список.
    """
    if not dropped or not config.strict_input:
        return []
    rendered = ", ".join(f'"{name}"' for name in dropped)
    return [f"ignored_fields: [{rendered}]"]


def _merge_warnings(*groups: Sequence[str]) -> list[str]:
    """Объединяет предупреждения без дублей, сохраняя порядок.

    Args:
        *groups: группы предупреждений.

    Returns:
        list[str]: объединённый список.
    """
    merged: list[str] = []
    for group in groups:
        for warning in group:
            if warning not in merged:
                merged.append(warning)
    return merged


class Session:
    """Владелец состояния сессии и оркестратор стадий.

    Единственная изменяемость ядра: все переходы статусов, ревизии и инвалидации
    проходят через методы экземпляра. Стадии — чистые функции ``(state, params)``.
    """

    def __init__(self,
                 config: Config,
                 *,
                 state: SessionState | None = None) -> None:
        """Создаёт новую сессию либо оборачивает существующее состояние.

        Args:
            config: конфигурация сессии (используется при создании нового состояния).
            state: готовое состояние (например, после ``restore``).
        """
        self._state: SessionState = state if state is not None else _build_initial_state(
            config)

    # ------------------------------------------------------------------ чтение

    @property
    def state(self) -> SessionState:
        """Текущее состояние сессии без глубокого копирования.

        Returns:
            SessionState: внутреннее состояние (только для чтения вызывающим кодом).
        """
        return self._state

    @property
    def config(self) -> Config:
        """Конфигурация сессии.

        Returns:
            Config: конфигурация из состояния.
        """
        return self._state.config

    def get_state(self) -> SessionState:
        """Возвращает полную глубокую копию состояния (включая историю ревизий).

        Returns:
            SessionState: независимая копия состояния.
        """
        return self._state.model_copy(deep=True)

    def status(self, stage_id: StageId) -> StageStatus:
        """Возвращает статус стадии.

        Args:
            stage_id: идентификатор стадии.

        Returns:
            StageStatus: текущий статус.
        """
        return self._state.status(stage_id)

    def result(self, stage_id: StageId) -> StageResult | None:
        """Возвращает актуальный результат стадии.

        Args:
            stage_id: идентификатор стадии.

        Returns:
            StageResult | None: результат либо ``None``.
        """
        return self._state.result(stage_id)

    def control_point(self, stage_id: StageId) -> ControlPoint | None:
        """Описывает CP стадии в текущем состоянии.

        Args:
            stage_id: идентификатор стадии.

        Returns:
            ControlPoint | None: описание CP либо ``None``, если CP у стадии нет.
        """
        spec = get_spec(stage_id)
        if spec.control_point is None:
            return None
        try:
            return spec.control_point(self._state)
        except Exception:  # noqa: BLE001 - описание CP не должно ломать прогон
            logger.exception("не удалось описать CP стадии %s", stage_id)
            return None

    def pending_control_point(self) -> ControlPoint | None:
        """Возвращает CP, ожидающую ввода (для UI-слоя).

        Returns:
            ControlPoint | None: CP стадии в статусе ``AWAITING_INPUT`` либо ``None``.
        """
        for stage_id in graph.ORDER:
            if self._state.status(stage_id) is not StageStatus.AWAITING_INPUT:
                continue
            result = self._state.result(stage_id)
            if result is not None and result.control_point is not None:
                return result.control_point
            return self.control_point(stage_id)
        return None

    # --------------------------------------------------------------- прогон

    def run_until(self, stage_id: StageId) -> list[StageResult]:
        """Выполняет стадии по порядку до ``stage_id`` включительно.

        Актуальные (``DONE`` с совпадающим ``input_hash``) стадии пропускаются.
        Выполнение останавливается на обязательной CP (``AWAITING_INPUT``) и на ошибке.

        Args:
            stage_id: целевая стадия.

        Returns:
            list[StageResult]: результаты, созданные или обновлённые этим вызовом.
        """
        target = graph.ORDER.index(stage_id)
        produced: list[StageResult] = []
        for current in graph.ORDER[:target + 1]:
            result = self._process_stage(current)
            if result is None:
                continue
            produced.append(result)
            if result.status in _TERMINAL_BLOCKING:
                logger.debug("run_until остановлен на %s (%s)", current,
                             result.status.value)
                break
        logger.debug("run_until(%s): новых результатов %d", stage_id,
                     len(produced))
        return produced

    def advance(self) -> StageResult:
        """Делает один шаг: выполняет ближайшую неактуальную стадию.

        Returns:
            StageResult: результат шага; если все стадии ``DONE`` — их последний результат.
        """
        candidate = self._next_actionable_stage()
        if candidate is None:
            last = graph.ORDER[-1]
            existing = self._state.result(last)
            if existing is not None:
                logger.debug(
                    "advance(): все стадии DONE, возвращён результат %s", last)
                return existing
            return StageResult(stage_id=last,
                               status=StageStatus.DONE,
                               revision=self._state.revision_counter)

        result = self._process_stage(candidate)
        if result is None:
            last = self._state.result(graph.ORDER[-1])
            return last if last is not None else StageResult(
                stage_id=candidate)
        return result

    def submit(self, stage_id: StageId, user_input: dict) -> StageResult:
        """Валидирует пользовательский ввод CP и выполняет стадию.

        Args:
            stage_id: идентификатор стадии.
            user_input: ввод пользователя/UI (валидируется моделью стадии).

        Returns:
            StageResult: результат стадии; ошибки валидации — в ``errors``.
        """
        spec = get_spec(stage_id)
        control_point = self.control_point(stage_id)

        raw = dict(user_input or {})
        merged = control_point.merge_defaults(
            raw) if control_point is not None else raw
        payload, dropped = _filter_params(spec.params_model,
                                          merged,
                                          stage_id=stage_id)
        ignored = _ignored_warnings(self._state.config, dropped)

        try:
            params = spec.params_model.model_validate(payload)
        except ValidationError as exc:
            logger.info("submit(%s): ошибка валидации ввода", stage_id)
            errors: list[StageError] = errors_from_pydantic(exc,
                                                            stage_id=stage_id)
            failure = StageResult.failure(
                stage_id,
                errors,
                revision=_next_revision(self._state),
                control_point=control_point,
                warnings=ignored,
            )
            self._state.set_result(failure)
            _refresh_current_stage(self._state)
            return failure

        params_dict = params.model_dump(mode="json")
        self._store_params(stage_id, params_dict)

        previous = self._state.result(stage_id)
        if previous is not None and previous.input_hash:
            invalidate_from(self._state, stage_id)

        return self._execute(stage_id,
                             params,
                             control_point=control_point,
                             extra_warnings=ignored)

    def rerun(
        self,
        stage_id: StageId,
        new_params: dict | None = None,
        keep_downstream_if_compatible: bool = False,
    ) -> StageResult:
        """Переигрывает стадию, инвалидируя downstream (§5 CONTRACT.md).

        Args:
            stage_id: переигрываемая стадия.
            new_params: новые параметры стадии (``None`` — прежние).
            keep_downstream_if_compatible: переиспользовать downstream при совпадении
                ``input_hash``.

        Returns:
            StageResult: результат переигранной стадии.
        """
        spec = get_spec(stage_id)
        control_point = self.control_point(stage_id)

        if new_params is None:
            raw: dict[str, Any] = dict(self._state.stage_params_of(stage_id))
        else:
            raw = dict(new_params)
            if control_point is not None:
                raw = control_point.merge_defaults(raw)

        payload, dropped = _filter_params(spec.params_model,
                                          raw,
                                          stage_id=stage_id)
        ignored = _ignored_warnings(self._state.config, dropped)

        try:
            params = spec.params_model.model_validate(payload)
        except ValidationError as exc:
            logger.info("rerun(%s): ошибка валидации новых параметров",
                        stage_id)
            errors = errors_from_pydantic(exc, stage_id=stage_id)
            return StageResult.failure(
                stage_id,
                errors,
                revision=_next_revision(self._state),
                control_point=control_point,
                warnings=ignored,
            )

        params_dict = params.model_dump(mode="json")
        new_hash = _expected_input_hash(self._state, stage_id, params_dict)

        if keep_downstream_if_compatible:
            invalidated = invalidate_incompatible(self._state, stage_id,
                                                  new_hash)
            logger.debug(
                "rerun(%s, keep_downstream=True): инвалидировано %d потомков",
                stage_id,
                len(invalidated),
            )
        else:
            invalidate_from(self._state, stage_id)

        self._store_params(stage_id, params_dict)
        return self._execute(stage_id,
                             params,
                             control_point=control_point,
                             extra_warnings=ignored)

    def invalidate(self, stage_id: StageId) -> frozenset[StageId]:
        """Помечает ветку стадии как ``STALE`` без перезапуска.

        Args:
            stage_id: стадия, с которой начинается инвалидация.

        Returns:
            frozenset[StageId]: инвалидированные стадии.
        """
        return invalidate_from(self._state, stage_id)

    # ----------------------------------------------------------- внутреннее

    def _control_point_blocks(self, stage_id: StageId) -> bool:
        """Проверяет, должна ли обязательная CP остановить прогон.

        Args:
            stage_id: идентификатор стадии.

        Returns:
            bool: ``True``, если CP обязательна и auto-режим не включён.
        """
        config = self._state.config
        if config.automation.is_auto(stage_id):
            return False
        return config.control_points.is_required(stage_id)

    def _store_params(self, stage_id: StageId, params_dict: dict[str,
                                                                 Any]) -> None:
        """Сохраняет принятые параметры стадии (и парной стадии общей CP).

        Args:
            stage_id: идентификатор стадии.
            params_dict: параметры в JSON-виде.
        """
        self._state.stage_params[stage_id] = params_dict
        twin = _SHARED_CONTROL_POINT.get(stage_id)
        if twin is not None:
            self._state.stage_params[twin] = dict(params_dict)

    def _prepared_params(
            self, stage_id: StageId,
            control_point: ControlPoint | None) -> tuple[BaseModel, list[str]]:
        """Строит модель параметров стадии из сохранённых значений или дефолтов CP.

        Args:
            stage_id: идентификатор стадии.
            control_point: описание CP стадии (если есть).

        Returns:
            tuple[BaseModel, list[str]]: провалидированные параметры стадии
            и предупреждения об отброшенных полях.

        Raises:
            ValidationError: если параметры не соответствуют модели стадии.
        """
        spec = get_spec(stage_id)
        stored = self._state.stage_params_of(stage_id)
        if stored:
            source: dict[str, Any] = dict(stored)
        elif control_point is not None:
            source = control_point.merge_defaults({})
        else:
            source = {}
        payload, dropped = _filter_params(spec.params_model,
                                          source,
                                          stage_id=stage_id)
        params = spec.params_model.model_validate(payload)
        return params, _ignored_warnings(self._state.config, dropped)

    def _apply_outputs(self, result: StageResult) -> None:
        """Переносит известные ключи ``outputs`` в поля состояния.

        Args:
            result: успешный результат стадии.
        """
        mapping = _OUTPUT_FIELDS.get(result.stage_id, {})
        unmapped = set(result.outputs) - set(mapping)
        if unmapped:
            logger.debug(
                "outputs стадии %s содержат ключи без маппинга в состояние: %s",
                result.stage_id,
                sorted(unmapped),
            )
        for output_key, field_name in mapping.items():
            if output_key not in result.outputs:
                continue
            value = result.outputs[output_key]
            if value is None:
                continue
            try:
                setattr(self._state, field_name, value)
            except Exception:  # noqa: BLE001 - несовпадение типа не должно ронять прогон
                logger.warning(
                    "не удалось записать outputs[%s] стадии %s в поле %s",
                    output_key,
                    result.stage_id,
                    field_name,
                )

    def _execute(
        self,
        stage_id: StageId,
        params: BaseModel,
        *,
        control_point: ControlPoint | None = None,
        extra_warnings: Sequence[str] | None = None,
    ) -> StageResult:
        """Выполняет стадию, штампует её метаданными и публикует результат.

        Args:
            stage_id: идентификатор стадии.
            params: провалидированные параметры стадии.
            control_point: описание CP (сохраняется в результат).
            extra_warnings: дополнительные предупреждения (например, ``ignored_fields``).

        Returns:
            StageResult: опубликованный результат стадии.
        """
        spec = get_spec(stage_id)
        params_dict = params.model_dump(mode="json")
        input_hash = _expected_input_hash(self._state, stage_id, params_dict)
        params_hash = compute_params_hash(params_dict)
        revision = _next_revision(self._state)

        try:
            result = spec.fn(self._state, params)
            if not isinstance(result, StageResult):
                raise StageExecutionError(
                    f"стадия {stage_id!r} вернула {type(result)!r} вместо StageResult",
                    stage_id=stage_id.value,
                )
        except CoreError as exc:
            logger.warning("стадия %s завершилась ошибкой: %s", stage_id,
                           exc.message)
            result = StageResult.failure(
                stage_id,
                [exc.to_stage_error(stage_id)],
                revision=revision,
                control_point=control_point,
                warnings=list(extra_warnings or []),
                params=params_dict,
            )
        except Exception as exc:  # noqa: BLE001 - любое исключение стадии → FAILED
            logger.exception("непредвиденная ошибка в стадии %s", stage_id)
            error = StageExecutionError(
                f"внутренняя ошибка стадии {stage_id!r}: {exc}",
                code="internal_error",
                stage_id=stage_id.value,
                exception=type(exc).__name__,
            )
            result = StageResult.failure(
                stage_id,
                [error.to_stage_error(stage_id)],
                revision=revision,
                control_point=control_point or self.control_point(stage_id),
                warnings=list(extra_warnings or []),
                params=params_dict,
            )

        stamped = result.model_copy(
            update={
                "revision":
                revision,
                "input_hash":
                input_hash,
                "params_hash":
                params_hash,
                "params":
                params_dict,
                "control_point":
                result.control_point or control_point,
                "warnings":
                _merge_warnings(result.warnings, list(extra_warnings or [])),
            })
        if stamped.status is StageStatus.DONE:
            self._apply_outputs(stamped)
        self._state.set_result(stamped)
        _refresh_current_stage(self._state)
        logger.debug(
            "стадия %s завершена: status=%s, revision=%d",
            stage_id,
            stamped.status.value,
            revision,
        )
        return stamped

    def _process_stage(self, stage_id: StageId) -> StageResult | None:
        """Обрабатывает одну стадию: пропускает актуальные, гейтит CP, выполняет.

        Args:
            stage_id: идентификатор стадии.

        Returns:
            StageResult | None: новый/обновлённый результат либо ``None``, если стадия актуальна.
        """
        spec = get_spec(stage_id)
        current = self._state.result(stage_id)
        stored = self._state.stage_params_of(stage_id)

        if current is not None and current.status is StageStatus.DONE and current.input_hash:
            expected = _expected_input_hash(self._state, stage_id, stored)
            if expected == current.input_hash:
                logger.debug("стадия %s актуальна, пропуск", stage_id)
                return None

        if current is not None and current.status is StageStatus.STALE:
            reset_stale(self._state)
            current = self._state.result(stage_id)

        control_point = self.control_point(stage_id)
        needs_input = (spec.requires_control_point
                       and control_point is not None and not stored
                       and self._control_point_blocks(stage_id))
        if needs_input:
            if current is not None and current.status is StageStatus.AWAITING_INPUT:
                logger.debug("стадия %s уже ожидает ввода на CP", stage_id)
                return current
            awaiting = StageResult.awaiting(stage_id,
                                            control_point,
                                            revision=_next_revision(
                                                self._state))
            self._state.set_result(awaiting)
            _refresh_current_stage(self._state)
            logger.debug("стадия %s ожидает ввода на CP %s", stage_id,
                         control_point.title)
            return awaiting

        try:
            params, extra_warnings = self._prepared_params(
                stage_id, control_point)
        except ValidationError as exc:
            errors = errors_from_pydantic(exc, stage_id=stage_id)
            failure = StageResult.failure(
                stage_id,
                errors,
                revision=_next_revision(self._state),
                control_point=control_point,
            )
            self._state.set_result(failure)
            _refresh_current_stage(self._state)
            return failure

        return self._execute(stage_id,
                             params,
                             control_point=control_point,
                             extra_warnings=extra_warnings)

    def _next_actionable_stage(self) -> StageId | None:
        """Находит стадию, которую нужно обработать следующей.

        Returns:
            StageId | None: стадия или ``None``, если все стадии ``DONE``.
        """
        current = self._state.current_stage
        if current is not None and not self._state.is_done(current):
            return current
        for stage_id in graph.ORDER:
            if not self._state.is_done(stage_id):
                return stage_id
        return None

    # ------------------------------------------------------- (де)сериализация

    def snapshot(self) -> str:
        """Сериализует состояние сессии в JSON.

        Returns:
            str: ``SessionState.model_dump_json()``.
        """
        return self._state.to_json()

    @classmethod
    def restore(cls, json_str: str) -> "Session":
        """Восстанавливает сессию из JSON-снимка.

        Args:
            json_str: строка, полученная из ``snapshot()``.

        Returns:
            Session: сессия с восстановленным состоянием.

        Raises:
            ValueError: если ``schema_version`` не поддерживается.
        """
        state = SessionState.from_json(json_str)
        logger.debug("восстановлена сессия %s", state.session_id)
        return cls(config=state.config, state=state)

    def export_report(self,
                      path: str | Path,
                      fmt: ReportFormat | str = "json") -> Path:
        """Экспортирует отчёт в файл (делегирует в ``core.report.export``).

        Args:
            path: путь назначения.
            fmt: формат отчёта (``"json"`` или ``"md"``).

        Returns:
            Path: путь записанного файла.

        Raises:
            ImportError: если слой ``core.report`` ещё не реализован.
        """
        from core.report import export  # ленивый импорт: слой появится на шаге 4

        return export(self._state, path, fmt)


__all__ = ["Session"]

# TODO(contract): в §2.18 не описан маппинг outputs → поля SessionState; здесь он задан
# таблицей _OUTPUT_FIELDS (S9.results → criteria_results). Ключи вне таблицы логируются.
# TODO(contract): spec.validate по-прежнему не вызывается в _process_stage — проверки
# предусловий стадий реализованы, но пока декоративны.
