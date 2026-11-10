from pathlib import Path
from typing import Any

from ttt.core.domain.config import Config
from ttt.core.domain.control import ControlPoint
from ttt.core.domain.results import StageResult
from ttt.core.domain.session import SessionState
from ttt.core.enums import ReportFormat, StageId, StageStatus


class Session:

    def __init__(self,
                 config: Config,
                 *,
                 state: SessionState | None = None) -> None:
        ...

    @property
    def state(self) -> SessionState:
        ...

    def get_state(self) -> SessionState:
        """Глубокая копия состояния (включая историю ревизий)."""

    def status(self, stage_id: StageId) -> StageStatus:
        ...

    def result(self, stage_id: StageId) -> StageResult | None:
        ...

    def control_point(self, stage_id: StageId) -> ControlPoint | None:
        """CP текущей стадии или None."""

    def pending_control_point(self) -> ControlPoint | None:
        """CP, ожидающий ввода (для UI-слоя)."""

    def run_until(self, stage_id: StageId) -> list[StageResult]:
        """Выполняет стадии по порядку до stage_id включительно; останавливается на обязательной CP
        (AWAITING_INPUT) либо на ошибке (FAILED). Возвращает результаты этого вызова."""

    def advance(self) -> StageResult:
        """Один шаг: следующая стадия или повтор ожидающей CP."""

    def submit(self, stage_id: StageId, user_input: dict[str,
                                                         Any]) -> StageResult:
        """Валидирует ввод через params_model, сохраняет параметры, выполняет стадию.
        Ошибки валидации → StageResult(status=FAILED, errors=[...]), исключений наружу нет."""

    def rerun(self,
              stage_id: StageId,
              new_params: dict[str, Any] | None = None,
              keep_downstream_if_compatible: bool = False) -> StageResult:
        """Переигрывает стадию: stage_id + downstream → STALE (outputs в истории),
        затем выполняет stage_id с новыми параметрами."""

    def invalidate(self, stage_id: StageId) -> frozenset[StageId]:
        """Ручная инвалидация ветки без перезапуска."""

    def snapshot(self) -> str:
        """SessionState.model_dump_json()."""

    @classmethod
    def restore(cls, json_str: str) -> Session:
        """SessionState.model_validate_json() + проверка schema_version."""

    def export_report(self,
                      path: str | Path,
                      fmt: ReportFormat | str = "json") -> Path:
        """Экспорт отчёта (использует S11-выходы, при необходимости достраивает их)."""
