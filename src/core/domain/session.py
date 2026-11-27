"""Состояние сессии: конфиг, выходы стадий, история ревизий, сериализация."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from core.domain.config import Config
from core.domain.criteria import ComparisonTable, CriteriaResult, CriteriaSettings
from core.domain.dataset import DataContext, Dataset
from core.domain.distributions import (
    ParameterEstimates,
    TheoreticalCDF,
    TheoreticalFreqs,
    TheoreticalProbs,
)
from core.domain.hypothesis import HypothesisSelection
from core.domain.results import StageResult
from core.domain.variation import EDF, Histogram, VariationSeries
from core.enums import DistributionId, StageId, StageStatus


class SessionState(BaseModel):
    """Полное сериализуемое состояние сессии: конфиг, данные, выходы стадий, история ревизий."""

    model_config = ConfigDict(extra="forbid", validate_assignment=False)

    schema_version: Literal[1] = Field(
        default=1,
        description="Версия схемы состояния; проверяется при restore.",
    )
    session_id: str = Field(
        default_factory=lambda: uuid4().hex,
        min_length=8,
        description="Идентификатор сессии.",
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Создание сессии (UTC).",
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Последнее изменение состояния (UTC).",
    )

    # --- S0 -----------------------------------------------------------------
    config: Config = Field(description="Конфигурация сессии (CP1).")

    # --- S1 -----------------------------------------------------------------
    dataset: Dataset | None = Field(default=None,
                                    description="Загруженные наблюдения.")
    context: DataContext | None = Field(default=None,
                                        description="Контекст данных (CP2).")
    validation: dict[str, Any] = Field(
        default_factory=dict,
        description=
        "Отчёт валидации S1: пропуски, выбросы, ограничения, размер.",
    )

    # --- S2 / S3 ------------------------------------------------------------
    variation: VariationSeries | None = Field(
        default=None, description="Вариационный ряд (S2).")
    edf: EDF | None = Field(
        default=None, description="Эмпирическая функция распределения (S3).")
    histogram: Histogram | None = Field(
        default=None, description="Гистограмма/частости (S3).")

    # --- S4 -----------------------------------------------------------------
    hypothesis: HypothesisSelection | None = Field(
        default=None,
        description="Кандидаты и выбранные законы (S4, CP4).",
    )

    # --- S5..S9 -------------------------------------------------------------
    estimates: dict[DistributionId, ParameterEstimates] = Field(
        default_factory=dict,
        description="Оценки параметров по законам (S5, CP5).",
    )
    cdf: dict[DistributionId, TheoreticalCDF] = Field(
        default_factory=dict,
        description="Теоретические CDF (S6).",
    )
    probs: dict[DistributionId, TheoreticalProbs] = Field(
        default_factory=dict,
        description="Теоретические вероятности интервалов (S7).",
    )
    freqs: dict[DistributionId, TheoreticalFreqs] = Field(
        default_factory=dict,
        description="Ожидаемые/наблюдаемые частоты (S8).",
    )
    criteria_settings: CriteriaSettings | None = Field(
        default=None,
        description="Принятые на CP5 настройки критериев.",
    )
    criteria_results: dict[DistributionId, list[CriteriaResult]] = Field(
        default_factory=dict,
        description="Результаты критериев по законам (S9).",
    )

    # --- S10 / S11 ----------------------------------------------------------
    comparison: ComparisonTable | None = Field(
        default=None,
        description="Таблица сравнения законов (S10, CP6).",
    )
    selected: DistributionId | None = Field(
        default=None, description="Выбранный лучший закон (CP6).")
    rationale: str = Field(default="",
                           description="Обоснование выбора закона.")
    report: dict[str, Any] = Field(
        default_factory=dict,
        description="Сводка отчёта (S11) без внешних путей.",
    )

    # --- Машинерия стадий ---------------------------------------------------
    stage_params: dict[StageId, dict[str, Any]] = Field(
        default_factory=dict,
        description="Последние принятые параметры CP по стадиям.",
    )
    results: dict[StageId, StageResult] = Field(
        default_factory=dict,
        description="Актуальный результат каждой стадии.",
    )
    history: dict[StageId, list[StageResult]] = Field(
        default_factory=dict,
        description=
        "История ревизий по стадиям: revision, timestamp, params_hash, status.",
    )
    artifacts: dict[str, Any] = Field(
        default_factory=dict,
        description="Разделяемые артефакты сессии (например, пути к файлам).",
    )
    revision_counter: int = Field(
        default=0,
        ge=0,
        description="Глобальный счётчик ревизий (монотонный).",
    )
    current_stage: StageId | None = Field(
        default=None,
        description="Стадия, на которой сессия остановилась (CP/ошибка).",
    )

    def result(self, stage_id: StageId) -> StageResult | None:
        """Возвращает актуальный результат стадии.

        Args:
            stage_id: идентификатор стадии.

        Returns:
            StageResult | None: результат стадии либо ``None``, если стадия не запускалась.
        """
        return self.results.get(stage_id)

    def status(self, stage_id: StageId) -> StageStatus:
        """Возвращает статус стадии.

        Args:
            stage_id: идентификатор стадии.

        Returns:
            StageStatus: статус из результата либо ``PENDING``.
        """
        res = self.results.get(stage_id)
        return res.status if res is not None else StageStatus.PENDING

    def is_done(self, stage_id: StageId) -> bool:
        """Проверяет, что стадия завершена успешно и не устарела.

        Args:
            stage_id: идентификатор стадии.

        Returns:
            bool: ``True``, если статус стадии — ``DONE``.
        """
        return self.status(stage_id) is StageStatus.DONE

    def stage_params_of(self, stage_id: StageId) -> dict[str, Any]:
        """Возвращает копию принятых параметров стадии.

        Args:
            stage_id: идентификатор стадии.

        Returns:
            dict[str, Any]: параметры стадии (пустой dict, если не заданы).
        """
        return dict(self.stage_params.get(stage_id, {}))

    def revisions(self, stage_id: StageId) -> list[StageResult]:
        """Возвращает историю ревизий стадии.

        Args:
            stage_id: идентификатор стадии.

        Returns:
            list[StageResult]: ревизии в порядке возрастания ``revision``.
        """
        return list(self.history.get(stage_id, []))

    def set_result(self, result: StageResult) -> None:
        """Публикует результат стадии: актуальная ссылка, история, служебные поля.

        Args:
            result: результат, который нужно зафиксировать в состоянии.
        """
        self.results[result.stage_id] = result
        self.history.setdefault(result.stage_id, []).append(result)
        self.revision_counter = max(self.revision_counter, result.revision)
        self.updated_at = datetime.now(timezone.utc)
        self.current_stage = (result.stage_id if result.status
                              in (StageStatus.AWAITING_INPUT,
                                  StageStatus.FAILED) else None)

    @property
    def histories(self) -> dict[StageId, list[StageResult]]:
        """Синоним поля ``history`` (история ревизий по стадиям).

        Returns:
            dict[StageId, list[StageResult]]: тот же словарь, что и ``history``.
        """
        return self.history

    def to_json(self) -> str:
        """Сериализует состояние в JSON.

        Returns:
            str: JSON-представление состояния (``model_dump_json``).
        """
        return self.model_dump_json()

    @classmethod
    def from_json(cls, raw: str) -> "SessionState":
        """Восстанавливает состояние из JSON и проверяет версию схемы.

        Args:
            raw: JSON-строка, полученная из ``snapshot()``.

        Returns:
            SessionState: провалидированное состояние.

        Raises:
            ValueError: если ``schema_version`` не поддерживается.
        """
        state = cls.model_validate_json(raw)
        if state.schema_version != 1:
            raise ValueError(
                f"неподдерживаемая schema_version: {state.schema_version}")
        return state


__all__ = ["SessionState"]
