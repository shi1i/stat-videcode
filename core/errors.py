# core/errors.py
"""Исключения ядра: структурированные ошибки без ``sys.exit``."""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from core.domain.results import StageError
from core.enums import StageId


class CoreError(Exception):
    """Базовое исключение ядра; ``code`` — машиночитаемый идентификатор."""

    code: str = "core_error"

    def __init__(self,
                 message: str,
                 *,
                 code: str | None = None,
                 **details: Any) -> None:
        """Создаёт исключение с кодом и деталями.

        Args:
            message: человекочитаемое сообщение.
            code: код ошибки (по умолчанию — код класса).
            **details: дополнительные детали для ``StageError.details``.
        """
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code
        self.details: dict[str, Any] = dict(details)

    def to_stage_error(self, stage_id: StageId | None = None) -> StageError:
        """Преобразует исключение в ``StageError``.

        Args:
            stage_id: стадия-источник ошибки.

        Returns:
            StageError: структурированная ошибка.
        """
        return StageError(
            code=self.code,
            message=self.message,
            stage_id=stage_id,
            details=dict(self.details),
        )


class StageValidationError(CoreError):
    """Ошибка валидации ввода стадии."""

    code = "stage_validation"


class StageExecutionError(CoreError):
    """Ошибка выполнения стадии."""

    code = "stage_execution"


class MissingDependencyError(CoreError):
    """Не выполнена зависимость стадии / стадия не зарегистрирована."""

    code = "missing_dependency"


class InvalidStageTransition(CoreError):
    """Недопустимый переход или повторная регистрация стадии."""

    code = "invalid_transition"


class DataValidationError(CoreError):
    """Данные не прошли валидацию."""

    code = "data_validation"


class SerializationError(CoreError):
    """Ошибка (де)сериализации сессии."""

    code = "serialization"


class ReportExportError(CoreError):
    """Ошибка экспорта отчёта."""

    code = "report_export"


def errors_from_pydantic(exc: ValidationError,
                         *,
                         stage_id: StageId | None = None) -> list[StageError]:
    """Преобразует ``ValidationError`` в список структурированных ошибок.

    Args:
        exc: ошибка валидации pydantic v2.
        stage_id: стадия-источник ошибки.

    Returns:
        list[StageError]: по одной ошибке на каждую проблему.
    """
    return [
        StageError(
            code="validation_error",
            message=error.get("msg", "некорректное значение"),
            field=".".join(str(part) for part in error.get("loc", ())) or None,
            stage_id=stage_id,
            details={
                "type": error.get("type", ""),
                "input": error.get("input")
            },
        ) for error in exc.errors()
    ]


__all__ = [
    "CoreError",
    "DataValidationError",
    "InvalidStageTransition",
    "MissingDependencyError",
    "ReportExportError",
    "SerializationError",
    "StageExecutionError",
    "StageValidationError",
    "errors_from_pydantic",
]
