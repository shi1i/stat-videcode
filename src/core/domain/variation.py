"""Вариационный ряд, эмпирическая функция распределения и гистограмма (S2–S3)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator

from core.enums import BinningRule


class BinningSpec(BaseModel):
    """Правило разбиения на интервалы и его результат."""

    model_config = ConfigDict(extra="forbid")

    rule: BinningRule = Field(default=BinningRule.STURGES,
                              description="Применённое правило разбиения.")
    n_bins: int = Field(default=0,
                        ge=0,
                        le=1000,
                        description="Число интервалов.")
    bin_edges: list[float] = Field(
        default_factory=list, description="Границы интервалов (возрастающие).")
    manual: bool = Field(default=False,
                         description="Заданы ли границы вручную.")
    min_expected: float | None = Field(
        default=None,
        gt=0,
        description="Порог объединения редких интервалов, если задавался.",
    )

    @model_validator(mode="after")
    def _check_edges(self) -> "BinningSpec":
        """Проверяет согласованность числа интервалов и границ.

        Returns:
            BinningSpec: та же модель, если инварианты выполнены.

        Raises:
            ValueError: если границы не возрастают или ``n_bins`` не соответствует им.
        """
        if self.bin_edges:
            if any(b <= a for a, b in zip(self.bin_edges, self.bin_edges[1:])):
                raise ValueError("bin_edges должны быть строго возрастающими")
            if self.n_bins and self.n_bins != len(self.bin_edges) - 1:
                raise ValueError("n_bins должен быть равен len(bin_edges) - 1")
        return self


class VariationSeries(BaseModel):
    """Отсортированная выборка, ранги, числовые характеристики, уникальные значения."""

    model_config = ConfigDict(extra="forbid")

    dataset_name: str = Field(default="data", description="Имя набора данных.")
    values: list[float] = Field(
        default_factory=list,
        description="Отсортированная по возрастанию выборка.")
    ranks: list[float] = Field(
        default_factory=list,
        description="Ранги наблюдений (средние при связях).")
    unique_values: list[float] = Field(
        default_factory=list,
        description="Уникальные значения по возрастанию.")
    counts: list[int] = Field(default_factory=list,
                              description="Частоты уникальных значений.")
    mean: float | None = Field(default=None, description="Выборочное среднее.")
    variance: float | None = Field(default=None,
                                   ge=0,
                                   description="Выборочная дисперсия.")
    std: float | None = Field(default=None,
                              ge=0,
                              description="Выборочное стандартное отклонение.")
    skewness: float | None = Field(default=None,
                                   description="Выборочная асимметрия.")
    kurtosis: float | None = Field(default=None,
                                   description="Выборочный эксцесс.")
    minimum: float | None = Field(default=None, description="Минимум выборки.")
    maximum: float | None = Field(default=None,
                                  description="Максимум выборки.")
    median: float | None = Field(default=None, description="Медиана.")
    mode: float | None = Field(
        default=None,
        description="Мода (первая по возрастанию при равенстве частот).")
    discrete: bool = Field(default=False,
                           description="Трактуется ли ряд как дискретный.")

    @model_validator(mode="after")
    def _check_consistency(self) -> "VariationSeries":
        """Проверяет сортированность и согласованность параллельных списков.

        Returns:
            VariationSeries: та же модель, если инварианты выполнены.

        Raises:
            ValueError: если выборка не отсортирована или списки разной длины.
        """
        if any(b < a for a, b in zip(self.values, self.values[1:])):
            raise ValueError("values должны быть отсортированы по возрастанию")
        if self.ranks and len(self.ranks) != len(self.values):
            raise ValueError("длина ranks должна совпадать с длиной values")
        if len(self.unique_values) != len(self.counts):
            raise ValueError("длины unique_values и counts должны совпадать")
        return self

    @property
    def n(self) -> int:
        """Число наблюдений в ряду.

        Returns:
            int: длина ``values``.
        """
        return len(self.values)

    @property
    def is_discrete(self) -> bool:
        """Признак дискретного ряда.

        Returns:
            bool: значение поля ``discrete``.
        """
        return self.discrete


class EDF(BaseModel):
    """Эмпирическая функция распределения: узлы ``x`` и значения ``cdf``."""

    model_config = ConfigDict(extra="forbid")

    x: list[float] = Field(default_factory=list,
                           description="Узлы сетки (возрастающие).")
    cdf: list[float] = Field(default_factory=list,
                             description="Значения ЭФР в узлах, [0, 1].")
    stepwise: bool = Field(
        default=False,
        description="Ступенчатая ли функция (дискретные данные).")
    total: int = Field(
        default=0,
        ge=0,
        description="Число наблюдений, по которым построена ЭФР.")

    @model_validator(mode="after")
    def _check_lengths(self) -> "EDF":
        """Проверяет согласованность ``x`` и ``cdf``.

        Returns:
            EDF: та же модель, если инварианты выполнены.

        Raises:
            ValueError: если длины не совпадают или значения ЭФР вне [0, 1].
        """
        if len(self.x) != len(self.cdf):
            raise ValueError("длины x и cdf должны совпадать")
        if any(item < 0 or item > 1 for item in self.cdf):
            raise ValueError("cdf должен лежать в [0, 1]")
        return self


class Histogram(BaseModel):
    """Гистограмма: границы интервалов, частоты, плотности, ширины."""

    model_config = ConfigDict(extra="forbid")

    bin_edges: list[float] = Field(
        default_factory=list, description="Границы интервалов (возрастающие).")
    counts: list[int] = Field(default_factory=list,
                              description="Абсолютные частоты по интервалам.")
    density: list[float] = Field(
        default_factory=list,
        description="Плотность (для непрерывных данных).")
    widths: list[float] = Field(default_factory=list,
                                description="Ширины интервалов.")
    total: int = Field(default=0, ge=0, description="Сумма частот.")
    rule: BinningRule = Field(default=BinningRule.STURGES,
                              description="Правило разбиения.")
    relative: bool = Field(default=False,
                           description="Хранятся ли частости вместо частот.")

    @model_validator(mode="after")
    def _check_lengths(self) -> "Histogram":
        """Проверяет согласованность длин параллельных списков.

        Returns:
            Histogram: та же модель, если инварианты выполнены.

        Raises:
            ValueError: если длины списков не соответствуют числу интервалов.
        """
        if not self.bin_edges:
            return self
        expected = len(self.bin_edges) - 1
        for name, seq in (
            ("counts", self.counts),
            ("density", self.density),
            ("widths", self.widths),
        ):
            if seq and len(seq) != expected:
                raise ValueError(
                    f"длина {name} должна быть равна len(bin_edges) - 1")
        if any(b <= a for a, b in zip(self.bin_edges, self.bin_edges[1:])):
            raise ValueError("bin_edges должны быть строго возрастающими")
        return self


__all__ = ["BinningSpec", "EDF", "Histogram", "VariationSeries"]
