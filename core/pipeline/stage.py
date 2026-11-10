from dataclasses import dataclass
from typing import Callable, Protocol, runtime_checkable

from pydantic import BaseModel

from ttt.core.domain.control import ControlPoint
from ttt.core.domain.results import StageError, StageResult
from ttt.core.domain.session import SessionState
from ttt.core.enums import StageId

StageFn = Callable[[SessionState, BaseModel], StageResult]


@runtime_checkable
class Stage(Protocol):
    """Интерфейс стадии: зависимости, валидация, выполнение, описание CP."""
    stage_id: StageId
    depends_on: frozenset[StageId]

    def validate(self, state: SessionState) -> list[StageError]:
        ...

    def run(self, state: SessionState, params: BaseModel) -> StageResult:
        ...

    def describe_control_point(self,
                               state: SessionState) -> ControlPoint | None:
        ...


@dataclass(frozen=True, slots=True)
class StageSpec:
    """Метаданные стадии: fn, модель параметров, CP, зависимости."""
    stage_id: StageId
    depends_on: frozenset[StageId]
    params_model: type[BaseModel]
    fn: StageFn
    control_point: Callable[[SessionState], ControlPoint | None] | None
    validate: Callable[[SessionState], list[StageError]] | None
    requires_control_point: bool


class FunctionStage:
    """Адаптер StageSpec → Stage (реализация интерфейса Stage над одной функцией)."""

    def __init__(self, spec: StageSpec) -> None:
        ...
