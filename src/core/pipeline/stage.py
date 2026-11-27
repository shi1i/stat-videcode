"""Протокол стадии, тип функции стадии и адаптер ``StageSpec`` → ``Stage``."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping, Protocol, runtime_checkable

from pydantic import BaseModel

from core.domain.control import ControlPoint
from core.domain.results import StageError, StageResult
from core.domain.session import SessionState
from core.enums import StageId

logger = logging.getLogger(__name__)

StageFn = Callable[[SessionState, BaseModel], StageResult]
"""Функция стадии: чистая функция ``(state, params) -> StageResult``."""

ControlPointFn = Callable[[SessionState], ControlPoint | None]
"""Функция описания CP: ``state -> ControlPoint | None``."""

ValidateFn = Callable[[SessionState], "list[StageError]"]
"""Функция предусловий стадии: ``state -> list[StageError]``."""


@runtime_checkable
class Stage(Protocol):
    """Интерфейс стадии: зависимости, валидация, выполнение, описание CP."""

    stage_id: StageId
    depends_on: frozenset[StageId]

    def validate(self, state: SessionState) -> list[StageError]:
        """Проверяет предусловия выполнения стадии.

        Args:
            state: состояние сессии.

        Returns:
            list[StageError]: список проблем (пустой, если стадия выполнима).
        """
        ...

    def run(self, state: SessionState, params: BaseModel) -> StageResult:
        """Выполняет стадию.

        Args:
            state: состояние сессии (не мутируется стадией).
            params: провалидированные параметры стадии.

        Returns:
            StageResult: результат выполнения.
        """
        ...

    def describe_control_point(self,
                               state: SessionState) -> ControlPoint | None:
        """Описывает контрольную точку стадии.

        Args:
            state: состояние сессии.

        Returns:
            ControlPoint | None: описание CP либо ``None``, если CP у стадии нет.
        """
        ...


@dataclass(frozen=True, slots=True)
class StageSpec:
    """Метаданные стадии: функция, модель параметров, CP, зависимости."""

    stage_id: StageId
    depends_on: frozenset[StageId]
    params_model: type[BaseModel]
    fn: StageFn
    control_point: ControlPointFn | None = None
    validate: ValidateFn | None = field(default=None)
    requires_control_point: bool = False


class FunctionStage:
    """Адаптер ``StageSpec`` → ``Stage``: реализация интерфейса над одной функцией."""

    def __init__(self, spec: StageSpec) -> None:
        """Сохраняет спецификацию стадии.

        Args:
            spec: метаданные стадии.
        """
        self._spec = spec

    @property
    def spec(self) -> StageSpec:
        """Возвращает спецификацию стадии.

        Returns:
            StageSpec: исходная спецификация.
        """
        return self._spec

    @property
    def stage_id(self) -> StageId:
        """Идентификатор стадии.

        Returns:
            StageId: идентификатор из спецификации.
        """
        return self._spec.stage_id

    @property
    def depends_on(self) -> frozenset[StageId]:
        """Зависимости стадии.

        Returns:
            frozenset[StageId]: непосредственные предки.
        """
        return self._spec.depends_on

    def validate(self, state: SessionState) -> list[StageError]:
        """Проверяет предусловия через функцию спецификации.

        Args:
            state: состояние сессии.

        Returns:
            list[StageError]: список проблем (пустой, если валидатор не задан).
        """
        if self._spec.validate is None:
            return []
        return list(self._spec.validate(state))

    def run(self, state: SessionState,
            params: BaseModel | Mapping[str, Any]) -> StageResult:
        """Выполняет стадию, при необходимости валидируя «сырые» параметры.

        Args:
            state: состояние сессии.
            params: модель параметров либо словарь для ``params_model.model_validate``.

        Returns:
            StageResult: результат выполнения.

        Raises:
            ValidationError: если словарь параметров не соответствует модели стадии.
        """
        prepared = params
        if not isinstance(params, BaseModel):
            prepared = self._spec.params_model.model_validate(dict(params))
        logger.debug("запуск стадии %s", self._spec.stage_id)
        return self._spec.fn(state, prepared)

    def describe_control_point(self,
                               state: SessionState) -> ControlPoint | None:
        """Описывает CP стадии через функцию спецификации.

        Args:
            state: состояние сессии.

        Returns:
            ControlPoint | None: описание CP либо ``None``.
        """
        if self._spec.control_point is None:
            return None
        return self._spec.control_point(state)

    def __repr__(self) -> str:
        """Краткое представление адаптера для логов.

        Returns:
            str: строка вида ``FunctionStage(stage_id='S0')``.
        """
        return f"FunctionStage(stage_id={self._spec.stage_id.value!r})"


__all__ = [
    "ControlPointFn",
    "FunctionStage",
    "Stage",
    "StageFn",
    "StageSpec",
    "ValidateFn",
]
