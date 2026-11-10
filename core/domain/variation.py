from pydantic import BaseModel


class BinningSpec(BaseModel):
    """Правило разбиения и итоговые границы интервалов."""


class VariationSeries(BaseModel):
    """Отсортированная выборка, ранги, числовые характеристики, уникальные значения."""

    @property
    def is_discrete(self) -> bool:
        ...

    @property
    def n(self) -> int:
        ...


class EDF(BaseModel):
    """Эмпирическая функция распределения: x и cdf."""


class Histogram(BaseModel):
    """bin_edges, counts, density, ширины интервалов."""
