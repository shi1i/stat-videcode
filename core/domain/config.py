"""Конфигурация сессии (S0, CP1): автоматизация, визуализация, CP, расчёты, логирование.

Только декларации pydantic v2: без I/O и без обращений к scipy/numpy.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from core.domain.criteria import CriteriaSettings
from core.enums import BinningRule, StageId


class AutomationConfig(BaseModel):
    """Флаги автоматизации: глобальный режим и переопределения по стадиям."""

    model_config = ConfigDict(extra="forbid")

    enabled: bool = Field(
        default=False,
        description=
        "Если True — стадии идут без остановки на CP; CP доступна для просмотра.",
    )
    per_stage: dict[StageId, bool] = Field(
        default_factory=dict,
        description="Индивидуальные переопределения: {StageId: True/False}.",
    )
    stop_on_error: bool = Field(
        default=True,
        description="Останавливать прогон при FAILED стадии.",
    )
    max_stage_retries: int = Field(
        default=0,
        ge=0,
        le=5,
        description="Сколько раз автоматически повторять упавшую стадию.",
    )

    def is_auto(self, stage_id: StageId) -> bool:
        """Проверяет, должна ли стадия идти без остановки на CP.

        Args:
            stage_id: идентификатор стадии.

        Returns:
            bool: значение из ``per_stage`` либо глобальный флаг ``enabled``.
        """
        return self.per_stage.get(stage_id, self.enabled)


class VisualizationConfig(BaseModel):
    """Флаги визуализации для UI-слоя (ядро их хранит, но не исполняет)."""

    model_config = ConfigDict(extra="forbid")

    enabled: bool = Field(default=True,
                          description="Включена ли визуализация в UI.")
    show_edf: bool = Field(default=True, description="Показывать ЭФР.")
    show_histogram: bool = Field(default=True,
                                 description="Показывать гистограмму.")
    show_theoretical_pdf: bool = Field(
        default=True, description="Показывать теоретическую PDF.")
    show_theoretical_cdf: bool = Field(
        default=True, description="Показывать теоретическую CDF.")
    show_comparison_chart: bool = Field(
        default=True, description="Показывать график сравнения законов.")
    show_residuals: bool = Field(
        default=False, description="Показывать остатки f_obs − f_exp.")
    figure_dpi: int = Field(default=120,
                            ge=50,
                            le=600,
                            description="DPI рисунков для UI.")
    max_plot_points: int = Field(
        default=2000,
        ge=50,
        le=100_000,
        description="Лимит точек на график (прореживание делает UI).",
    )


class ControlPointConfig(BaseModel):
    """Политика обязательности контрольных точек (CP1–CP6)."""

    model_config = ConfigDict(extra="forbid")

    required: bool = Field(default=True,
                           description="Обязательны ли CP по умолчанию.")
    required_stages: list[StageId] = Field(
        default_factory=list,
        description=
        "Стадии, для которых CP обязательна независимо от флага required.",
    )
    allow_skip: bool = Field(
        default=True,
        description=
        "Разрешено ли пропускать CP (submit с пустым вводом = принять defaults).",
    )
    preview_artifacts: bool = Field(
        default=True,
        description="Показывать ли preview_artifacts в ControlPoint для UI.",
    )

    def is_required(self, stage_id: StageId) -> bool:
        """Определяет, обязательна ли CP для стадии.

        Args:
            stage_id: идентификатор стадии.

        Returns:
            bool: ``False``, если у стадии нет CP; иначе ``required`` или явное включение.
        """
        if stage_id.control_point is None:
            return False
        return self.required or stage_id in self.required_stages


class ComputationConfig(BaseModel):
    """Настройки расчётов, используемые стадиями по умолчанию."""

    model_config = ConfigDict(extra="forbid")

    binning_rule: BinningRule = Field(
        default=BinningRule.STURGES,
        description=
        "Правило разбиения на интервалы (Sturges/Scott/FD/manual/unique).",
    )
    manual_bin_edges: list[float] | None = Field(
        default=None,
        description=
        "Явные границы интервалов; обязательны при binning_rule=manual.",
    )
    max_bins: int = Field(default=30,
                          ge=2,
                          le=200,
                          description="Верхняя граница числа интервалов.")
    min_expected: float = Field(
        default=5.0,
        gt=0,
        description=
        "Порог объединения редких интервалов (n·p >= min_expected).",
    )
    alpha: float = Field(
        default=0.05,
        gt=0,
        lt=1,
        description="Уровень значимости по умолчанию для критериев согласия.",
    )
    yastremsky_theta: float | None = Field(
        default=None,
        gt=0,
        description=
        "θ критерия Ястремского; None → берётся Config.yastremsky_theta.",
    )
    binomial_n: int | None = Field(
        default=None,
        ge=1,
        description=
        "Фиксированное n биномиального закона; None → int(max(values)) + warning.",
    )
    ks_lilliefors: bool = Field(
        default=False,
        description=
        "Применять поправку Лиллиефорса для normal/exponential (иначе только warning).",
    )
    ks_min_n: int = Field(default=20,
                          ge=5,
                          description="Минимальный объём выборки для KS.")
    min_bins_for_chi2: int = Field(default=3,
                                   ge=2,
                                   description="Минимум интервалов для χ².")
    min_sample_size: int = Field(default=8,
                                 ge=2,
                                 description="Минимум наблюдений для анализа.")
    outlier_z: float | None = Field(
        default=None,
        gt=0,
        description="Порог |z| для пометки выбросов; None — не помечать.",
    )

    @model_validator(mode="after")
    def _check_binning(self) -> "ComputationConfig":
        """Проверяет согласованность правил разбиения и порогов.

        Returns:
            ComputationConfig: та же модель, если инварианты выполнены.

        Raises:
            ValueError: при несогласованных ``manual_bin_edges`` или ``max_bins``.
        """
        if self.binning_rule is BinningRule.MANUAL:
            if not self.manual_bin_edges or len(self.manual_bin_edges) < 2:
                raise ValueError(
                    "binning_rule=manual требует manual_bin_edges (>= 2 значений)"
                )
            if any(b <= a for a, b in zip(self.manual_bin_edges,
                                          self.manual_bin_edges[1:])):
                raise ValueError(
                    "manual_bin_edges должны быть строго возрастающими")
        if self.max_bins < self.min_bins_for_chi2:
            raise ValueError("max_bins должен быть >= min_bins_for_chi2")
        return self


class LoggingConfig(BaseModel):
    """Настройки логирования: ядро пишет только через ``logging``, без ``print``."""

    model_config = ConfigDict(extra="forbid")

    level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = Field(
        default="INFO",
        description="Уровень логирования ядра.",
    )
    logger_name: str = Field(default="core",
                             min_length=1,
                             description="Имя корневого логгера ядра.")
    propagate: bool = Field(
        default=False, description="Пробрасывать ли записи в root-логгер.")


class Config(BaseModel):
    """Конфигурация сессии (S0, CP1); сериализуется в JSON без потерь."""

    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    title: str = Field(
        default="Статистический анализ",
        min_length=1,
        max_length=200,
        description="Заголовок исследования (уходит в отчёт).",
    )
    seed: int = Field(
        default=42,
        ge=0,
        le=2**32 - 1,
        description="Seed для всех случайных операций (воспроизводимость).",
    )
    yastremsky_theta: float = Field(
        default=0.5,
        gt=0,
        description="θ критерия Ястремского по умолчанию.",
    )
    strict_input: bool = Field(
        default=True,
        description=
        "Запрещать неизвестные поля в пользовательском вводе CP (extra=forbid).",
    )
    automation: AutomationConfig = Field(
        default_factory=AutomationConfig,
        description="Флаги автоматизации по стадиям.",
    )
    visualization: VisualizationConfig = Field(
        default_factory=VisualizationConfig,
        description="Флаги визуализации для UI.",
    )
    control_points: ControlPointConfig = Field(
        default_factory=ControlPointConfig,
        description=
        "Политика обязательности контрольных точек (в т.ч. mandatory-флаги).",
    )
    computation: ComputationConfig = Field(
        default_factory=ComputationConfig,
        description="Настройки расчётов стадий.",
    )
    logging: LoggingConfig = Field(
        default_factory=LoggingConfig,
        description="Настройки логирования ядра.",
    )

    @field_validator("title")
    @classmethod
    def _strip_title(cls, value: str) -> str:
        """Убирает пробелы по краям заголовка и запрещает пустую строку.

        Args:
            value: исходный заголовок.

        Returns:
            str: очищенный заголовок.

        Raises:
            ValueError: если после очистки строка пуста.
        """
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("title не может быть пустым")
        return cleaned

    @model_validator(mode="after")
    def _check_consistency(self) -> "Config":
        """Подставляет θ Ястремского по умолчанию, если он не задан явно.

        Returns:
            Config: та же модель с согласованными вложенными настройками.
        """
        if self.computation.yastremsky_theta is None:
            self.computation.yastremsky_theta = self.yastremsky_theta
        return self

    def to_json(self) -> str:
        """Сериализует конфигурацию в JSON.

        Returns:
            str: JSON-представление (``model_dump_json``).
        """
        return self.model_dump_json(indent=2)

    @classmethod
    def from_json(cls, raw: str) -> "Config":
        """Восстанавливает конфигурацию из JSON.

        Args:
            raw: JSON-строка.

        Returns:
            Config: провалидированная конфигурация.
        """
        return cls.model_validate_json(raw)


__all__ = [
    "AutomationConfig",
    "ComputationConfig",
    "Config",
    "ControlPointConfig",
    "CriteriaSettings",
    "LoggingConfig",
    "VisualizationConfig",
]
