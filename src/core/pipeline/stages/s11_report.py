"""S11 ``report`` (CP6): сборка отчёта (JSON/Markdown) и подготовка экспорта."""

from __future__ import annotations

import logging
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from core.domain.control import ControlPoint, FieldSpec
from core.domain.report import Report, ReportSection
from core.domain.results import StageError, StageResult
from core.domain.session import SessionState
from core.enums import FieldType, ReportFormat, StageId
from core.pipeline.graph import DEPENDENCIES
from core.pipeline.stage import StageSpec
from core.pipeline.stages.s10_comparison import describe_control_point as _describe_cp6

logger = logging.getLogger(__name__)


class S11Params(BaseModel):
    """Параметры CP6 для отчёта: форматы, путь экспорта, включение артефактов."""

    model_config = ConfigDict(extra="forbid")

    formats: list[ReportFormat] | None = Field(default=None,
                                               description="Форматы экспорта.")
    output_path: str | None = Field(default=None,
                                    description="Путь экспорта отчёта.")
    include_artifacts: bool = Field(default=True,
                                    description="Включать ли артефакты.")


def _dataset_summary(state: SessionState) -> dict[str, Any]:
    """Собирает сводку по данным для отчёта.

    Args:
        state: состояние сессии.

    Returns:
        dict[str, Any]: объём, пропуски, выбросы, минимум/максимум.
    """
    dataset = state.dataset
    variation = state.variation
    summary: dict[str, Any] = dict(state.validation or {})
    if dataset is not None:
        summary.setdefault("n", dataset.n)
        summary.setdefault("name", dataset.name)
        summary.setdefault("source", dataset.source.value)
    if variation is not None:
        summary.setdefault("mean", variation.mean)
        summary.setdefault("std", variation.std)
        summary.setdefault("min", variation.minimum)
        summary.setdefault("max", variation.maximum)
        summary.setdefault("discrete", variation.is_discrete)
    return summary


def _build_report(state: SessionState) -> Report:
    """Строит отчёт из состояния сессии.

    Args:
        state: состояние сессии.

    Returns:
        Report: полный отчёт сессии.
    """
    try:
        from core.report.builder import build_report  # ленивый импорт слоя report
    except ImportError:
        logger.debug(
            "S11: core.report не реализован, отчёт собирается локально")
        return _local_report(state)
    return build_report(state)


def _local_report(state: SessionState) -> Report:
    """Собирает минимальный отчёт средствами доменного слоя.

    Args:
        state: состояние сессии.

    Returns:
        Report: отчёт без рендеринга в Markdown.
    """
    warnings: list[str] = []
    for result in state.results.values():
        warnings.extend(result.warnings)

    sections = [
        ReportSection(
            key="summary",
            title="Сводка",
            kind="json",
            description="Данные, выбранный закон и обоснование.",
            data={
                "dataset":
                _dataset_summary(state),
                "selected":
                state.selected.value if state.selected is not None else None,
                "rationale":
                state.rationale,
            },
        )
    ]
    return Report(
        title=state.config.title,
        session_id=state.session_id,
        config=state.config,
        context=state.context,
        dataset_summary=_dataset_summary(state),
        variation=state.variation,
        histogram=state.histogram,
        edf=state.edf,
        candidates=(state.hypothesis.candidates
                    if state.hypothesis is not None else []),
        estimates=state.estimates,
        criteria_table=state.comparison,
        selected=state.selected,
        rationale=state.rationale,
        warnings=warnings,
        sections=sections,
    )


def validate(state: SessionState) -> list[StageError]:
    """Проверяет предусловия S11.

    Args:
        state: состояние сессии.

    Returns:
        list[StageError]: проблемы зависимостей.
    """
    errors: list[StageError] = []
    if state.comparison is None:
        errors.append(
            StageError(
                code="missing_comparison",
                message="S11 требует таблицу сравнения (S10)",
                stage_id=StageId.S11,
            ))
    if state.selected is None:
        errors.append(
            StageError(
                code="no_selected_law",
                message="закон не выбран (CP6)",
                stage_id=StageId.S11,
            ))
    return errors


def describe_control_point(state: SessionState) -> ControlPoint:
    """Описывает CP6 для стадии S11 (та же CP, что и у S10) с полями экспорта.

    Args:
        state: состояние сессии.

    Returns:
        ControlPoint: CP с ``stage_id=S11``.
    """
    base = _describe_cp6(state)
    fields = [
        *base.fields,
        FieldSpec(
            name="include_artifacts",
            type=FieldType.BOOLEAN,
            required=False,
            default=True,
            description="Включать ли таблицы/графики в отчёт.",
        ),
        FieldSpec(
            name="formats",
            type=FieldType.MULTI_ENUM,
            required=False,
            choices=[fmt.value for fmt in ReportFormat],
            default=[ReportFormat.JSON.value],
            multiple=True,
            description="Форматы экспорта отчёта.",
        ),
        FieldSpec(
            name="output_path",
            type=FieldType.STRING,
            required=False,
            description="Путь экспорта отчёта.",
        ),
    ]
    return base.model_copy(
        update={
            "stage_id": StageId.S11,
            "description": "Просмотр отчёта и подтверждение экспорта.",
            "fields": fields,
            "defaults": {
                **base.defaults,
                "include_artifacts": True,
                "formats": [ReportFormat.JSON.value],
            },
            "preview_artifacts": [*base.preview_artifacts, "report"],
        })


def run(state: SessionState, params: S11Params) -> StageResult:
    """Собирает отчёт и сохраняет его сводку в состоянии.

    Args:
        state: состояние сессии (мутируется: ``report``).
        params: параметры CP6 для отчёта.

    Returns:
        StageResult: ``outputs`` с ``report`` и пустыми ``paths``.
    """
    if state.comparison is None or state.selected is None:
        return StageResult.failure(
            StageId.S11,
            [
                StageError(
                    code="missing_comparison",
                    message=
                    "нет выбранного закона или таблицы сравнения (S10/CP6)",
                    stage_id=StageId.S11,
                )
            ],
            revision=0,
        )

    try:
        report = _build_report(state)
    except Exception as exc:  # noqa: BLE001
        logger.exception("S11: не удалось собрать отчёт")
        return StageResult.failure(
            StageId.S11,
            [
                StageError(
                    code="report_build_failed",
                    message=f"не удалось собрать отчёт: {exc}",
                    stage_id=StageId.S11,
                    details={"exception": type(exc).__name__},
                )
            ],
            revision=0,
        )

    payload = report.model_dump(mode="json")
    if not params.include_artifacts:
        payload["sections"] = [
            section for section in payload.get("sections", [])
            if section["kind"] == "text"
        ]
    state.report = payload

    warnings: list[str] = []
    if params.output_path:
        warnings.append(
            "путь экспорта учтён; файл пишет Session.export_report")
    logger.debug("S11: отчёт собран, секций=%d",
                 len(payload.get("sections", [])))
    return StageResult.success(
        StageId.S11,
        outputs={
            "report": payload,
            "paths": {}
        },
        revision=0,
        input_hash="",
        params_hash="",
        warnings=warnings,
    )


SPEC = StageSpec(
    stage_id=StageId.S11,
    depends_on=DEPENDENCIES[StageId.S11],
    params_model=S11Params,
    fn=run,
    control_point=describe_control_point,
    validate=validate,
    requires_control_point=True,
)

__all__ = ["SPEC", "S11Params", "describe_control_point", "run", "validate"]
