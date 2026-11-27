"""Отчёт (S11): секции и сводная модель результата исследования."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from core.domain.config import Config
from core.domain.criteria import ComparisonTable
from core.domain.dataset import DataContext
from core.domain.distributions import ParameterEstimates
from core.domain.hypothesis import HypothesisCandidate
from core.domain.variation import EDF, Histogram, VariationSeries
from core.enums import DistributionId


class ReportSection(BaseModel):
    """Секция отчёта: ключ, заголовок, вид содержимого и данные."""

    model_config = ConfigDict(extra="forbid")

    key: str = Field(min_length=1, description="Машиночитаемый ключ секции.")
    title: str = Field(min_length=1, description="Заголовок секции.")
    kind: Literal["text", "table", "json", "chart", "file"] = Field(
        default="text",
        description="Вид содержимого секции.",
    )
    description: str = Field(default="", description="Пояснение к секции.")
    data: Any = Field(default=None, description="JSON-нативные данные секции.")


class Report(BaseModel):
    """Полный отчёт: метаданные, контекст, данные S2–S3, кандидаты, оценки, критерии, выбор."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1] = Field(default=1,
                                       description="Версия схемы отчёта.")
    title: str = Field(default="Статистический анализ",
                       description="Заголовок отчёта.")
    generated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Момент формирования отчёта (UTC).",
    )
    session_id: str | None = Field(
        default=None, description="Идентификатор сессии-источника.")
    config: Config | None = Field(default=None,
                                  description="Конфигурация сессии (CP1).")
    context: DataContext | None = Field(default=None,
                                        description="Контекст данных (CP2).")
    dataset_summary: dict[str, Any] = Field(
        default_factory=dict,
        description=
        "Сводка по данным: объём, пропуски, выбросы, минимум/максимум.",
    )
    variation: VariationSeries | None = Field(
        default=None, description="Вариационный ряд (S2).")
    histogram: Histogram | None = Field(default=None,
                                        description="Гистограмма (S3).")
    edf: EDF | None = Field(
        default=None, description="Эмпирическая функция распределения (S3).")
    candidates: list[HypothesisCandidate] = Field(
        default_factory=list,
        description="Кандидаты-законы (S4).",
    )
    estimates: dict[DistributionId, ParameterEstimates] = Field(
        default_factory=dict,
        description="Оценки параметров по законам (S5).",
    )
    criteria_table: ComparisonTable | None = Field(
        default=None,
        description="Таблица сравнения и результаты критериев (S9–S10).",
    )
    selected: DistributionId | None = Field(
        default=None, description="Выбранный закон (CP6).")
    rationale: str = Field(default="",
                           description="Обоснование выбора закона.")
    warnings: list[str] = Field(
        default_factory=list,
        description="Сводные предупреждения исследования.")
    sections: list[ReportSection] = Field(
        default_factory=list, description="Секции отчёта для рендеринга.")


__all__ = ["Report", "ReportSection"]
