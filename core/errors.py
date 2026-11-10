class CoreError(Exception):
    """Базовое исключение ядра; code — машиночитаемый идентификатор."""
    code: str

    def __init__(self,
                 message: str,
                 *,
                 code: str = "core_error",
                 **details: Any) -> None:
        ...

    def to_stage_error(self, stage_id: StageId | None = None) -> StageError:
        ...


class StageValidationError(CoreError):
    ...  # code="stage_validation"


class StageExecutionError(CoreError):
    ...  # code="stage_execution"


class MissingDependencyError(CoreError):
    ...  # code="missing_dependency"


class InvalidStageTransition(CoreError):
    ...  # code="invalid_transition"


class DataValidationError(CoreError):
    ...  # code="data_validation"


class SerializationError(CoreError):
    ...  # code="serialization"


class ReportExportError(CoreError):
    ...  # code="report_export"


def errors_from_pydantic(exc: ValidationError,
                         *,
                         stage_id: StageId | None = None) -> list[StageError]:
    """ValidationError pydantic v2 → список структурированных StageError (loc → field)."""
    ...
