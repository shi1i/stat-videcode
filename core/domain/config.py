from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from core.enums import BinningRule, StageId, TailMerging


class AutomationConfig(BaseModel):
    """Флаги автоматизации: глобальный режим + переопределения по стадиям."""

    model_config = ConfigDict(extra="forbid")

    enabled: bool = Field(
        default=False,
        description="Если True — стадии идут без остановки на CP; CP доступна для просмотра.",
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
        default=0, ge=0, le=5,
        description="Сколько раз автоматически повторять упавшую стадию.",
    )

    def is_auto(self, stage_id: StageId) -> bool:
        """True, если стадия должна выполняться без остановки на CP."""
        return self.per_stage.get(stage_id, self.enabled)


class VisualizationConfig(BaseModel):
    """Флаги визуализации для UI-слоя (ядро их не исполняет, только хранит)."""

    model_config = ConfigDict(extra="forbid")

    enabled: bool = True
    show_edf: bool = True
    show_histogram: bool = True
    show_theoretical_pdf: bool = True
    show_theoretical_cdf: bool = True
    show_comparison_chart: bool = True
    show_residuals: bool = False
    figure_dpi: int = Field(default=120, ge=50, le=600)
    max_plot_points: int = Field(default=2000, ge=50, le=100_000)


class ControlPointConfig(BaseModel):
    """Политика обязательности контрольных точек."""

    model_config = ConfigDict(extra="forbid")

    required: bool = Field(
        default=True,
        description="Обязательны ли CP по умолчанию.",
    )
    required_stages: list[StageId] = Field(
        default_factory=list,
        description="Стадии, для которых CP обязательна независимо от флага required.",
    )
    allow_skip: bool = Field(
        default=True,
        description="Разрешено ли пропускать CP (submit с пустым вводом = принять defaults).",
    )
    preview_artifacts: bool = Field(
        default=True,
        description="Показывать ли preview_artifacts в ControlPoint для UI.",
    )

    def is_required(self, stage_id: StageId) -> bool:
        """True, если для стадии требуется остановка на CP."""
        if stage_id.control_point is None:
            return False
        return self.required or stage_id in self.required_stages


class ComputationConfig(BaseModel):
    """Настройки расчётов, используемые стадиями по умолчанию."""

    model_config = ConfigDict(extra="forbid")

    binning_rule: BinningRule = Field(
        default=BinningRule.STURGES,
        description="Правило разбиения на интервалы (Sturges/Scott/FD/manual/unique).",
    )
    manual_bin_edges: list[float] | None = Field(
        default=None,
        description="Явные границы интервалов; обязательны при binning_rule=manual.",
    )
    max_bins: int = Field(default=30, ge=2, le=200)
    min_expected: float = Field(
        default=5.0, gt=0,
        description="Порог объединения редких интервалов (n·p >= min_expected).",
    )
    alpha: float = Field(
        default=0.05, gt=0, lt=1,
        description="Уровень значимости по умолчанию для критериев согласия.",
    )
    yastremsky_theta: float | None = Field(
        default=None, gt=0,
        description="θ для критерия Ястремского; None → берётся Config.yastremsky_theta.",
    )
    binomial_n: int | None = Field(
        default=None, ge=1,
        description="Фиксированное n биномиального закона; None → int(max(values)) + warning.",
    )
    ks_lilliefors: bool = Field(
        default=False,
        description="Применять поправку Лиллиефорса для normal/exponential (требует statsmodels).",
    )
    ks_min_n: int = Field(default=20, ge=5, description="Минимальный объём выборки для KS.")
    min_bins_for_chi2: int = Field(default=3, ge=2, description="Минимум интервалов для χ².")
    min_sample_size: int = Field(default=8, ge=2, description="Минимум наблюдений для анализа.")
    outlier_z: float | None = Field(
        default=None, gt=0,
        description="Порог |z| для пометки выбросов; None — не помечать.",
    )

    @model_validator(mode="after")
    def _check_binning(self) -> "ComputationConfig":
        if self.binning_rule is BinningRule.MANUAL:
            if not self.manual_bin_edges or len(self.manual_bin_edges) < 2:
                raise ValueError("binning_rule=manual требует manual_bin_edges (>= 2 значений)")
            if any(b <= a for a, b in zip(self.manual_bin_edges, self.manual_bin_edges[1:])):
                raise ValueError("manual_bin_edges должны быть строго возрастающими")
        if self.max_bins < self.min_bins_for_chi2:
            raise ValueError("max_bins должен быть >= min_bins_for_chi2")
        return self


class LoggingConfig(BaseModel):
    """Настройки логирования: ядро пишет только через logging, без print."""

    model_config = ConfigDict(extra="forbid")

    level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    logger_name: str = Field(default="core", min_length=1)
    propagate: bool = False


class Config(BaseModel):
    """Конфигурация сессии (S0, CP1). Сериализуется в JSON без потерь."""

    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    title: str = Field(default="Статистический анализ", min_length=1, max_length=200)
    seed: int = Field(
        default=42, ge=0, le=2**32 - 1,
        description="Seed для всех случайных операций (воспроизводимость).",
    )
    yastremsky_theta: float = Field(
        default=0.5, gt=0,
        description="θ критерия Ястремского по умолчанию.",
    )
    strict_input: bool = Field(
        default=True,
        description="Запрещать неизвестные поля в пользовательском вводе CP (extra=forbid).",
    )
    automation: AutomationConfig = Field(default_factory=AutomationConfig)
    visualization: VisualizationConfig = Field(default_factory=VisualizationConfig)
    control_points: ControlPointConfig = Field(default_factory=ControlPointConfig)
    computation: ComputationConfig = Field(default_factory=ComputationConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)

    @field_validator("title")
    @classmethod
    def _strip_title(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("title не может быть пустым")
        return cleaned

    @model_validator(mode="after")
    def _check_consistency(self) -> "Config":
        if self.automation.enabled and self.control_points.required:
            # допустимо: CP остаётся доступной для просмотра, но не блокирует прогон
            pass
        if self.computation.yastremsky_theta is None:
            object.__setattr__(self.computation, "yastremsky_theta", self.yastremsky_theta)
        return self

    def to_json(self) -> str:
        """Сериализация конфигурации в JSON (model_dump_json)."""
        return self.model_dump_json(indent=2)

    @classmethod
    def from_json(cls, raw: str) -> "Config":
        """Десериализация из JSON (model_validate_json)."""
        return cls.model_validate_json(raw)