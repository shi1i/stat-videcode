"""Результаты стадий: структурированные ошибки, артефакты, StageResult."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from core.domain.control import ControlPoint
from core.enums import ArtifactKind, StageId, StageStatus


class StageError(BaseModel):
    """Структурированная ошибка стадии: код, сообщение, поле ввода, детали."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    code: str = Field(min_length=1,
                      description="Машиночитаемый код: 'data_validation', …")
    message: str = Field(min_length=1,
                         description="Человекочитаемое сообщение.")
    field: str | None = Field(
        default=None,
        description="Имя поля ввода/состояния, к которому относится ошибка.",
    )
    stage_id: StageId | None = Field(default=None,
                                     description="Стадия-источник ошибки.")
    details: dict[str, Any] = Field(
        default_factory=dict,
        description=
        "Дополнительные данные (ограничение, фактическое значение, loc).",
    )


class Artifact(BaseModel):
    """Артефакт для UI: таблица/график/JSON — inline payload или ссылка на файл."""

    model_config = ConfigDict(extra="forbid")

    key: str = Field(min_length=1,
                     description="Уникальный ключ артефакта внутри стадии.")
    kind: ArtifactKind = Field(default=ArtifactKind.JSON,
                               description="Вид артефакта.")
    media_type: str = Field(default="application/json",
                            description="MIME-тип.")
    description: str = Field(default="", description="Подпись для UI.")
    path: str | None = Field(
        default=None, description="Путь к файлу, если артефакт выгружен.")
    payload: Any = Field(
        default=None,
        description="JSON-нативные данные артефакта (таблица, ряд, точки).",
    )


class StageResult(BaseModel):
    """Результат выполнения стадии: статус, выходы, CP, ошибки, артефакты, ревизия."""

    model_config = ConfigDict(extra="forbid", validate_assignment=False)

    stage_id: StageId = Field(
        description="Стадия, к которой относится результат.")
    status: StageStatus = Field(default=StageStatus.PENDING,
                                description="Текущий статус стадии.")
    outputs: dict[str, Any] = Field(
        default_factory=dict,
        description="Выходные данные стадии (только JSON-нативные значения).",
    )
    control_point: ControlPoint | None = Field(
        default=None,
        description=
        "CP, ожидающая ввода (для AWAITING_INPUT) или просмотренная (для DONE).",
    )
    errors: list[StageError] = Field(
        default_factory=list,
        description="Структурированные ошибки; непустой список при FAILED.",
    )
    warnings: list[str] = Field(
        default_factory=list,
        description=
        "Предупреждения (KS при оценённых параметрах, Fisher и т.п.).",
    )
    artifacts: dict[str, Artifact] = Field(
        default_factory=dict,
        description=
        "Артефакты стадии по ключам (совпадают с ControlPoint.preview_artifacts).",
    )
    revision: int = Field(default=0,
                          ge=0,
                          description="Номер ревизии стадии в истории сессии.")
    input_hash: str = Field(
        default="",
        description=
        "sha256 входов стадии + параметров; критерий переиспользования downstream.",
    )
    params_hash: str = Field(
        default="",
        description="sha256 только пользовательских параметров стадии.",
    )
    params: dict[str, Any] = Field(
        default_factory=dict,
        description="Принятые (валидированные) параметры стадии.",
    )
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Момент создания результата (UTC).",
    )
    duration_ms: float | None = Field(
        default=None,
        ge=0,
        description="Длительность выполнения стадии, мс.",
    )

    @property
    def is_terminal(self) -> bool:
        """Признак терминального статуса.

        Returns:
            bool: ``True`` для DONE / FAILED / STALE.
        """
        return self.status in (StageStatus.DONE, StageStatus.FAILED,
                               StageStatus.STALE)

    @classmethod
    def success(
        cls,
        stage_id: StageId,
        *,
        outputs: dict[str, Any],
        revision: int,
        input_hash: str,
        params_hash: str,
        warnings: list[str] | None = None,
        artifacts: dict[str, Artifact] | None = None,
        control_point: ControlPoint | None = None,
        params: dict[str, Any] | None = None,
    ) -> "StageResult":
        """Создаёт успешный результат стадии.

        Args:
            stage_id: идентификатор стадии.
            outputs: выходные данные стадии (JSON-нативные).
            revision: номер ревизии.
            input_hash: хэш входов и параметров стадии.
            params_hash: хэш пользовательских параметров.
            warnings: предупреждения стадии.
            artifacts: артефакты стадии по ключам.
            control_point: просмотренная CP (если была).
            params: принятые параметры стадии.

        Returns:
            StageResult: результат со статусом DONE.
        """
        return cls(
            stage_id=stage_id,
            status=StageStatus.DONE,
            outputs=outputs,
            warnings=warnings or [],
            artifacts=artifacts or {},
            control_point=control_point,
            revision=revision,
            input_hash=input_hash,
            params_hash=params_hash,
            params=params or {},
        )

    @classmethod
    def failure(
        cls,
        stage_id: StageId,
        errors: list[StageError],
        *,
        revision: int,
        control_point: ControlPoint | None = None,
        warnings: list[str] | None = None,
        params: dict[str, Any] | None = None,
    ) -> "StageResult":
        """Создаёт результат с ошибками.

        Args:
            stage_id: идентификатор стадии.
            errors: список структурированных ошибок (непустой).
            revision: номер ревизии.
            control_point: CP, на которой возникла ошибка (если была).
            warnings: предупреждения стадии.
            params: принятые параметры стадии.

        Returns:
            StageResult: результат со статусом FAILED и пустыми ``outputs``.
        """
        return cls(
            stage_id=stage_id,
            status=StageStatus.FAILED,
            outputs={},
            errors=list(errors),
            warnings=warnings or [],
            control_point=control_point,
            revision=revision,
            params=params or {},
        )

    @classmethod
    def awaiting(
        cls,
        stage_id: StageId,
        control_point: ControlPoint,
        *,
        revision: int,
        warnings: list[str] | None = None,
    ) -> "StageResult":
        """Создаёт результат «ожидается ввод на CP».

        Args:
            stage_id: идентификатор стадии.
            control_point: описание CP, ожидающей ввода.
            revision: номер ревизии.
            warnings: предупреждения стадии.

        Returns:
            StageResult: результат со статусом AWAITING_INPUT.
        """
        return cls(
            stage_id=stage_id,
            status=StageStatus.AWAITING_INPUT,
            outputs={},
            control_point=control_point,
            warnings=warnings or [],
            revision=revision,
        )


__all__ = ["Artifact", "StageError", "StageResult"]
