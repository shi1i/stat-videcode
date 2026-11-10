from pydantic import BaseModel

from ttt.core.domain.control import ControlPoint
from ttt.core.domain.results import StageError, StageResult
from ttt.core.domain.session import SessionState
from ttt.core.pipeline.stage import StageSpec


class SNParams(BaseModel):
    """Модель пользовательского ввода CP N (валидируется в Session.submit)."""


def run(state: SessionState, params: SNParams) -> StageResult:
    """Чистая функция стадии; мутирует только копию/через help-еры, возвращает StageResult."""


def describe_control_point(state: SessionState) -> ControlPoint:
    """Декларативное описание CP: поля, дефолты, валидаторы, preview-артефакты."""


def validate(state: SessionState) -> list[StageError]:
    """Проверка предусловий (наличие зависимостей, данных, применимость)."""


SPEC: StageSpec
