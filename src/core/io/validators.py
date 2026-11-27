"""Валидация загруженных данных и контекста (структурированные ``StageError``)."""

from __future__ import annotations

import logging

import numpy as np

from core.domain.config import Config
from core.domain.dataset import DataContext, Dataset
from core.domain.results import StageError
from core.enums import StageId

logger = logging.getLogger(__name__)


def validate_context(context: DataContext) -> list[StageError]:
    """Проверяет согласованность контекста данных.

    Args:
        context: контекст данных.

    Returns:
        list[StageError]: найденные проблемы (пустой список при корректном контексте).
    """
    errors: list[StageError] = []

    if (context.lower_bound is not None and context.upper_bound is not None
            and context.lower_bound >= context.upper_bound):
        errors.append(
            StageError(
                code="invalid_bounds",
                message="нижняя граница должна быть меньше верхней",
                field="lower_bound",
                stage_id=StageId.S1,
                details={
                    "lower_bound": context.lower_bound,
                    "upper_bound": context.upper_bound,
                },
            ))

    if context.is_discrete and context.lower_bound is not None and context.lower_bound < 0:
        errors.append(
            StageError(
                code="data_validation",
                message=
                "дискретная величина не может иметь отрицательную нижнюю границу",
                field="lower_bound",
                stage_id=StageId.S1,
                details={"lower_bound": context.lower_bound},
            ))

    if context.is_discrete and context.upper_bound is not None:
        if abs(context.upper_bound - round(context.upper_bound)) > 1e-9:
            errors.append(
                StageError(
                    code="invalid_bounds",
                    message=
                    "для дискретной величины верхняя граница должна быть целой",
                    field="upper_bound",
                    stage_id=StageId.S1,
                    details={"upper_bound": context.upper_bound},
                ))

    if context.prior_notes and len(context.prior_notes) > 4000:
        errors.append(
            StageError(
                code="context_too_verbose",
                message=
                "априорные сведения слишком длинны (лимит 4000 символов)",
                field="prior_notes",
                stage_id=StageId.S1,
            ))

    return errors


def validate_dataset(
    dataset: Dataset,
    context: DataContext | None,
    config: Config,
) -> list[StageError]:
    """Проверяет набор данных на пригодность к анализу.

    Args:
        dataset: загруженные наблюдения.
        context: контекст данных (``None`` — проверки дискретности пропускаются).
        config: конфигурация сессии (пороги из ``config.computation``).

    Returns:
        list[StageError]: найденные проблемы; пустой список — данные пригодны.
    """
    computation = config.computation
    errors: list[StageError] = []

    if dataset.n == 0:
        return [
            StageError(
                code="empty_dataset",
                message="набор данных пуст",
                field="data",
                stage_id=StageId.S1,
            )
        ]

    if dataset.n < computation.min_sample_size:
        errors.append(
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

    if dataset.missing_count:
        errors.append(
            StageError(
                code="missing_values",
                message=f"отброшено пропусков: {dataset.missing_count}",
                field="data",
                stage_id=StageId.S1,
                details={
                    "missing_count": dataset.missing_count,
                    "n_used": dataset.n
                },
            ))

    values = np.asarray(dataset.values, dtype=float)

    if context is not None:
        if context.is_discrete:
            non_integer = int(np.sum(~np.isclose(values, np.round(values))))
            negative = int(np.sum(values < 0))
            if non_integer or negative:
                errors.append(
                    StageError(
                        code="discrete_violation",
                        message=
                        "для дискретной величины нужны целые неотрицательные значения",
                        field="data",
                        stage_id=StageId.S1,
                        details={
                            "n_non_integer": non_integer,
                            "n_negative": negative,
                        },
                    ))
        if context.lower_bound is not None and float(
                values.min()) < context.lower_bound:
            errors.append(
                StageError(
                    code="below_lower_bound",
                    message=
                    f"минимум {float(values.min()):g} ниже границы {context.lower_bound:g}",
                    field="data",
                    stage_id=StageId.S1,
                    details={
                        "min": float(values.min()),
                        "lower_bound": context.lower_bound
                    },
                ))
        if context.upper_bound is not None and float(
                values.max()) > context.upper_bound:
            errors.append(
                StageError(
                    code="above_upper_bound",
                    message=
                    f"максимум {float(values.max()):g} выше границы {context.upper_bound:g}",
                    field="data",
                    stage_id=StageId.S1,
                    details={
                        "max": float(values.max()),
                        "upper_bound": context.upper_bound
                    },
                ))

    if computation.outlier_z is not None and values.size > 2:
        std = float(np.std(values, ddof=1))
        if std > 0:
            z_scores = np.abs((values - float(np.mean(values))) / std)
            outliers = int(np.sum(z_scores > computation.outlier_z))
            if outliers:
                errors.append(
                    StageError(
                        code="outliers_detected",
                        message=
                        (f"обнаружено {outliers} выбросов при |z| > {computation.outlier_z:g}"
                         ),
                        field="data",
                        stage_id=StageId.S1,
                        details={
                            "n_outliers": outliers,
                            "threshold": computation.outlier_z
                        },
                    ))

    if errors:
        logger.info("validate_dataset: найдено проблем — %d", len(errors))
    return errors


__all__ = ["validate_context", "validate_dataset"]
