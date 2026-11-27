from __future__ import annotations

import logging
from pathlib import Path
from queue import Queue
from typing import Any

from core.domain.config import Config
from core.domain.dataset import Dataset
from core.domain.results import StageResult
from core.domain.session import SessionState
from core.enums import StageId, StageStatus
from core.io.loaders import load_any
from core.pipeline import Session

from .functions import config_payload, format_exception, stage_messages
from .messages import ExportResult, Failure, Message, Progress, Success
from .models import AnalysisRequest
from .protocols import DataLoader

logger = logging.getLogger(__name__)
_TOTAL_STAGES = 11


class CoreDataLoader:
    def load(self, source: Path) -> Dataset:
        return load_any(source)


def _publish_result(result: StageResult, queue: Queue[Message]) -> None:
    stage_number = min(result.stage_id.order, _TOTAL_STAGES)
    queue.put(Progress(stage_number, _TOTAL_STAGES, result.stage_id.title))
    if result.status is StageStatus.FAILED:
        details = stage_messages(result)
        raise RuntimeError("; ".join(details) or f"Стадия {result.stage_id} завершилась с ошибкой")


def _submit(
    session: Session,
    stage_id: StageId,
    payload: dict[str, Any],
    queue: Queue[Message],
) -> None:
    result = session.submit(stage_id, payload)
    _publish_result(result, queue)


def export_report(state: SessionState, path: Path, queue: Queue[Message]) -> None:
    try:
        from core.report import export

        target = export(state, path, fmt="md")
        queue.put(ExportResult(f"Отчёт сохранён: {target}"))
    except Exception as exc:  # noqa: BLE001
        logger.exception("UI report export failed")
        queue.put(ExportResult(format_exception(exc), error=True))


def run_analysis(
    request: AnalysisRequest,
    queue: Queue[Message],
    loader: DataLoader | None = None,
) -> None:
    try:
        data_loader = loader or CoreDataLoader()
        dataset = data_loader.load(request.source)
        session = Session(Config())

        _submit(
            session,
            StageId.S0,
            config_payload(request.config),
            queue,
        )
        _submit(
            session,
            StageId.S1,
            {"data": list(dataset.values), "context_confirmed": True},
            queue,
        )

        for _ in range(20):
            results = session.run_until(StageId.S11)
            for result in results:
                _publish_result(result, queue)

            current_stage = session.state.current_stage
            if current_stage is None:
                break
            current_result = session.result(current_stage)
            if current_result is None:
                break
            if current_result.status is StageStatus.FAILED:
                _publish_result(current_result, queue)
            if current_result.status is not StageStatus.AWAITING_INPUT:
                break

            control_point = current_result.control_point
            defaults = dict(control_point.defaults) if control_point else {}
            if current_stage is StageId.S4:
                defaults.update({
                    "families": [item.value for item in request.options.families],
                    "mode": "manual",
                })
            elif current_stage is StageId.S9:
                defaults["criteria"] = [item.value for item in request.options.criteria]
            _submit(session, current_stage, defaults, queue)
        else:
            raise RuntimeError("Pipeline не завершился за ожидаемое число шагов")

        if session.state.status(StageId.S11) is not StageStatus.DONE:
            raise RuntimeError("Pipeline не сформировал итоговый отчёт")
        queue.put(Success(session.get_state()))
    except Exception as exc:  # noqa: BLE001
        logger.exception("UI analysis worker failed")
        queue.put(Failure(format_exception(exc)))
