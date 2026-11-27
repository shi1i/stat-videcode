"""S1 ``data_input`` (CP2): загрузка данных и подтверждение контекста."""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from core.domain.control import ControlPoint, FieldSpec
from core.domain.dataset import DataContext, Dataset, ValidationReport
from core.domain.results import StageError, StageResult
from core.domain.session import SessionState
from core.enums import DatasetSource, FieldType, StageId, VariableType
from core.pipeline.graph import DEPENDENCIES
from core.pipeline.stage import StageSpec

logger = logging.getLogger(__name__)


class S1Params(BaseModel):
    """Параметры CP2: наблюдения (список, путь или JSON) и контекст."""

    model_config = ConfigDict(extra="forbid")

    data: list[float] | str | None = Field(
        default=None,
        description="Наблюдения: список чисел, путь к CSV/JSON или JSON-массив."
    )
    context: DataContext | None = Field(default=None,
                                        description="Контекст данных.")
    context_confirmed: bool = Field(default=False,
                                    description="Подтверждён ли контекст.")


def _load_dataset(state: SessionState, raw: list[float] | str) -> Dataset:
    """Загружает набор данных из списка или внешнего источника.

    Args:
        state: состояние сессии (источник конфигурации).
        raw: список чисел, путь к файлу или JSON-массив.

    Returns:
        Dataset: провалидированный набор данных.

    Raises:
        StageError: если загрузчик недоступен или источник не распознан.
    """
    if isinstance(raw, list):
        return Dataset.from_values(raw, name="data", source=DatasetSource.LIST)
    try:
        from core.io.loaders import load_any  # ленивый импорт слоя io
    except ImportError as exc:
        raise StageError(
            code="data_loader_unavailable",
            message="слой core.io не реализован; передайте наблюдения списком",
            field="data",
            stage_id=StageId.S1,
        ) from exc
    logger.debug("S1: загрузка данных через core.io.load_any(%r)", raw)
    return load_any(raw, config=state.config)


def _validate_data(
    dataset: Dataset,
    context: DataContext,
    state: SessionState,
) -> ValidationReport:
    """Строит отчёт валидации данных.

    Args:
        dataset: загруженные наблюдения.
        context: контекст данных.
        state: состояние сессии (настройки расчётов).

    Returns:
        ValidationReport: пропуски, выбросы, ограничения, минимум/максимум.
    """
    computation = state.config.computation
    values = np.asarray(dataset.values, dtype=float)
    report = ValidationReport(
        n_total=int(dataset.n + dataset.missing_count),
        n_used=int(dataset.n),
        n_missing=int(dataset.missing_count),
        min_value=float(values.min()) if values.size else None,
        max_value=float(values.max()) if values.size else None,
    )

    if dataset.n < computation.min_sample_size:
        report.issues.append(
            StageError(
                code="sample_too_small",
                message=
                (f"нужно не менее {computation.min_sample_size} наблюдений, получено {dataset.n}"
                 ),
                field="data",
                stage_id=StageId.S1,
                details={
                    "min_sample_size": computation.min_sample_size,
                    "n": dataset.n
                },
            ))

    if not values.size:
        return report

    non_integer = int(np.sum(~np.isclose(values, np.round(values))))
    negative = int(np.sum(values < 0))
    report.n_non_integer = non_integer
    report.n_negative = negative

    if context.is_discrete and (non_integer or negative):
        report.issues.append(
            StageError(
                code="discrete_violation",
                message=
                "для дискретной величины нужны целые неотрицательные значения",
                field="data",
                stage_id=StageId.S1,
                details={
                    "n_non_integer": non_integer,
                    "n_negative": negative
                },
            ))

    if context.lower_bound is not None and float(
            values.min()) < context.lower_bound:
        report.warnings.append(
            f"значения ниже объявленной нижней границы {context.lower_bound:g}"
        )
    if context.upper_bound is not None and float(
            values.max()) > context.upper_bound:
        report.warnings.append(
            f"значения выше объявленной верхней границы {context.upper_bound:g}"
        )

    if computation.outlier_z is not None and values.size > 2:
        std = float(np.std(values, ddof=1))
        if std > 0:
            z_scores = np.abs((values - float(np.mean(values))) / std)
            report.n_outliers = int(np.sum(z_scores > computation.outlier_z))
            if report.n_outliers:
                report.warnings.append(
                    f"обнаружено {report.n_outliers} выбросов при |z| > {computation.outlier_z:g}"
                )

    return report


def validate(state: SessionState) -> list[StageError]:
    """Проверяет предусловия S1.

    Args:
        state: состояние сессии.

    Returns:
        list[StageError]: проблемы конфигурации (пустой список при готовности).
    """
    errors: list[StageError] = []
    if state.config.computation.min_sample_size < 2:
        errors.append(
            StageError(
                code="invalid_config",
                message="min_sample_size должен быть >= 2",
                field="config.computation.min_sample_size",
                stage_id=StageId.S1,
            ))
    return errors


def describe_control_point(state: SessionState) -> ControlPoint:
    """Описывает CP2 — подтверждение данных и контекста.

    Args:
        state: состояние сессии.

    Returns:
        ControlPoint: CP со стадией ``S1``.
    """
    defaults: dict[str, Any] = {"context_confirmed": False}
    if state.dataset is not None:
        defaults["data"] = list(state.dataset.values)
    if state.context is not None:
        defaults["context"] = state.context.model_dump(mode="json")
    return ControlPoint(
        stage_id=StageId.S1,
        title="CP2",
        description=
        "Подтверждение данных и контекста: тип величины, единицы, ограничения.",
        fields=[
            FieldSpec(
                name="data",
                type=FieldType.ARRAY,
                required=False,
                items=FieldSpec(name="value",
                                type=FieldType.FLOAT,
                                required=True),
                description="Наблюдения (список чисел) или путь к файлу.",
            ),
            FieldSpec(
                name="context",
                type=FieldType.OBJECT,
                required=False,
                description="Контекст данных (DataContext).",
            ),
            FieldSpec(
                name="context_confirmed",
                type=FieldType.BOOLEAN,
                required=False,
                default=False,
                description="Подтверждён ли контекст пользователем.",
            ),
        ],
        defaults=defaults,
        validators=["data non_empty", "дискретность согласована с данными"],
        preview_artifacts=["dataset_preview", "validation"],
        required=state.config.control_points.is_required(StageId.S1),
        allow_skip=state.config.control_points.allow_skip,
    )


def run(state: SessionState, params: S1Params) -> StageResult:
    """Загружает данные, строит отчёт валидации и фиксирует контекст.

    Args:
        state: состояние сессии (мутируется: ``dataset``, ``context``, ``validation``).
        params: параметры CP2.

    Returns:
        StageResult: ``outputs`` с ``dataset``, ``context``, ``validation``;
        при блокирующих проблемах — ``FAILED`` с ``errors``.
    """
    if params.data is None and state.dataset is None:
        return StageResult.failure(
            StageId.S1,
            [
                StageError(
                    code="no_data",
                    message="данные не переданы",
                    field="data",
                    stage_id=StageId.S1,
                )
            ],
            revision=0,
        )

    try:
        dataset = (state.dataset if params.data is None else _load_dataset(
            state, params.data))
    except StageError as exc:
        return StageResult.failure(StageId.S1, [exc], revision=0)
    except Exception as exc:  # noqa: BLE001 - загрузчик не должен ронять стадию
        logger.exception("S1: не удалось загрузить данные")
        return StageResult.failure(
            StageId.S1,
            [
                StageError(
                    code="data_load_failed",
                    message=f"не удалось загрузить данные: {exc}",
                    field="data",
                    stage_id=StageId.S1,
                    details={"exception": type(exc).__name__},
                )
            ],
            revision=0,
        )

    context = params.context or state.context or DataContext(
        variable_type=VariableType.DISCRETE if np.
        allclose(dataset.values, np.round(dataset.values)
                 ) else VariableType.CONTINUOUS)

    report = _validate_data(dataset, context, state)
    state.dataset = dataset
    state.context = context
    state.validation = report.model_dump(mode="json")

    outputs = {
        "dataset": dataset,
        "context": context,
        "validation": report.model_dump(mode="json"),
    }
    if not report.ok:
        logger.info("S1: данные не прошли валидацию (%d проблем)",
                    len(report.issues))
        return StageResult.failure(StageId.S1, list(report.issues), revision=0)

    logger.debug("S1: загружено %d наблюдений", dataset.n)
    return StageResult.success(
        StageId.S1,
        outputs=outputs,
        revision=0,
        input_hash="",
        params_hash="",
        warnings=list(report.warnings),
    )


SPEC = StageSpec(
    stage_id=StageId.S1,
    depends_on=DEPENDENCIES[StageId.S1],
    params_model=S1Params,
    fn=run,
    control_point=describe_control_point,
    validate=validate,
    requires_control_point=True,
)

__all__ = ["SPEC", "S1Params", "describe_control_point", "run", "validate"]
