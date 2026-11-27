"""Теоретические распределения: семейства, оценки параметров, CDF, вероятности, частоты."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from core.enums import DistributionId, DistributionKind


class DistributionFamily(BaseModel):
    """Описание семейства распределения; привязка к scipy-объекту — в слое ``distributions``."""

    model_config = ConfigDict(extra="forbid")

    id: DistributionId = Field(
        description="Идентификатор закона из фиксированного перечня.")
    name: str = Field(min_length=1, description="Человекочитаемое имя закона.")
    scipy_name: str = Field(
        min_length=1,
        description="Имя объекта scipy.stats (например, 'norm').")
    kind: DistributionKind = Field(
        description="Тип закона (дискретный/непрерывный).")
    param_names: tuple[str, ...] = Field(
        default=(),
        description="Имена параметров в порядке передачи в scipy.",
    )
    support: tuple[float | None, float | None] = Field(
        default=(None, None),
        description="Носитель закона: (нижняя, верхняя граница).",
    )
    fit_kwargs: dict[str, Any] = Field(
        default_factory=dict,
        description=
        "Аргументы scipy.stats.fit (например, {'floc': 0} или bounds для n).",
    )
    warnings: list[str] = Field(
        default_factory=list,
        description="Статические предупреждения по закону (Fisher, χ²(k), …).",
    )

    @property
    def scipy_obj(self) -> None:
        """Заглушка разрешения scipy-объекта в слое domain.

        Returns:
            None: реальная привязка выполняется в ``core.distributions.families``.
        """
        return None

    @property
    def is_discrete(self) -> bool:
        """Признак дискретного закона.

        Returns:
            bool: ``True``, если ``kind=discrete``.
        """
        return self.kind is DistributionKind.DISCRETE


class ParameterEstimates(BaseModel):
    """Результат подгонки параметров (``scipy.stats.fit``) для одного закона."""

    model_config = ConfigDict(extra="forbid")

    distribution: DistributionId = Field(
        description="Закон, для которого выполнена подгонка.")
    params: dict[str, float] = Field(
        default_factory=dict,
        description=
        "Все аргументы scipy в порядке вызова: (shape…, loc, scale).",
    )
    fixed: dict[str, float] = Field(
        default_factory=dict,
        description=
        "Подмножество ``params``, зафиксированное при подгонке (floc=0, n=…).",
    )
    success: bool = Field(default=True, description="Успешна ли подгонка.")
    loglik: float | None = Field(
        default=None, description="Логарифм правдоподобия в оптимуме.")
    method: str = Field(default="scipy.stats.fit",
                        description="Метод оценивания (для отчёта).")
    warnings: list[str] = Field(default_factory=list,
                                description="Предупреждения подгонки.")

    @property
    def scipy_args(self) -> tuple[float, ...]:
        """Аргументы для передачи в ``dist.cdf/pdf/pmf``.

        Returns:
            tuple[float, ...]: значения ``params`` в порядке вставки.
        """
        return tuple(self.params.values())

    @property
    def n_estimated(self) -> int:
        """Число реально оценённых (не зафиксированных) параметров.

        Returns:
            int: количество параметров из ``params``, отсутствующих в ``fixed``.
        """
        return len([name for name in self.params if name not in self.fixed])


class TheoreticalCDF(BaseModel):
    """Теоретическая CDF на сетке ``x``; для дискретных законов — ступенчатая."""

    model_config = ConfigDict(extra="forbid")

    distribution: DistributionId = Field(description="Закон распределения.")
    x: list[float] = Field(default_factory=list,
                           description="Узлы сетки (возрастающие).")
    cdf: list[float] = Field(default_factory=list,
                             description="Значения CDF в узлах, [0, 1].")
    stepwise: bool = Field(default=False,
                           description="Ступенчатая ли функция.")

    @model_validator(mode="after")
    def _check_lengths(self) -> "TheoreticalCDF":
        """Проверяет согласованность ``x`` и ``cdf``.

        Returns:
            TheoreticalCDF: та же модель, если инварианты выполнены.

        Raises:
            ValueError: если длины не совпадают или значения вне [0, 1].
        """
        if len(self.x) != len(self.cdf):
            raise ValueError("длины x и cdf должны совпадать")
        if any(item < 0 or item > 1 for item in self.cdf):
            raise ValueError("cdf должен лежать в [0, 1]")
        return self


class TheoreticalProbs(BaseModel):
    """Вероятности попадания в интервалы S3 (согласованы с S3/S8)."""

    model_config = ConfigDict(extra="forbid")

    distribution: DistributionId = Field(description="Закон распределения.")
    bin_edges: list[float] = Field(default_factory=list,
                                   description="Границы интервалов.")
    probs: list[float] = Field(default_factory=list,
                               description="Вероятности интервалов, [0, 1].")
    stepwise: bool = Field(
        default=False,
        description="Считались ли вероятности по дискретной CDF.")

    @model_validator(mode="after")
    def _check_lengths(self) -> "TheoreticalProbs":
        """Проверяет, что число вероятностей равно числу интервалов.

        Returns:
            TheoreticalProbs: та же модель, если инварианты выполнены.

        Raises:
            ValueError: если длины не согласованы или вероятности вне [0, 1].
        """
        if self.bin_edges and len(self.probs) != len(self.bin_edges) - 1:
            raise ValueError(
                "длина probs должна быть равна len(bin_edges) - 1")
        if any(item < 0 or item > 1 for item in self.probs):
            raise ValueError("probs должны лежать в [0, 1]")
        return self


class MergedBins(BaseModel):
    """Результат объединения редких интервалов: наблюдаемые/ожидаемые и карта групп."""

    model_config = ConfigDict(extra="forbid")

    observed: list[int] = Field(
        default_factory=list,
        description="Наблюдаемые частоты после объединения.")
    expected: list[float] = Field(
        default_factory=list,
        description="Ожидаемые частоты после объединения.")
    group_map: list[list[int]] = Field(
        default_factory=list,
        description="Карта групп: индексы исходных интервалов в каждой группе.",
    )
    n_groups: int = Field(default=0,
                          ge=0,
                          description="Число групп после объединения.")
    merged: bool = Field(default=False,
                         description="Выполнялось ли объединение.")

    @model_validator(mode="after")
    def _check_lengths(self) -> "MergedBins":
        """Проверяет согласованность списков и карты групп.

        Returns:
            MergedBins: та же модель, если инварианты выполнены.

        Raises:
            ValueError: если длины не совпадают или ``n_groups`` не соответствует карте.
        """
        if len(self.observed) != len(self.expected):
            raise ValueError("длины observed и expected должны совпадать")
        if self.group_map and self.n_groups and self.n_groups != len(
                self.group_map):
            raise ValueError("n_groups должен быть равен len(group_map)")
        return self


class TheoreticalFreqs(BaseModel):
    """Ожидаемые частоты n·p, наблюдаемые частоты и карта объединения интервалов."""

    model_config = ConfigDict(extra="forbid")

    distribution: DistributionId = Field(description="Закон распределения.")
    bin_edges: list[float] = Field(
        default_factory=list,
        description="Границы интервалов после объединения.")
    observed: list[int] = Field(default_factory=list,
                                description="Наблюдаемые частоты.")
    expected: list[float] = Field(default_factory=list,
                                  description="Ожидаемые частоты n·p.")
    n: int = Field(default=0, ge=0, description="Объём выборки.")
    groups: list[list[int]] = Field(
        default_factory=list,
        description="Карта объединённых групп (индексы исходных интервалов).",
    )
    n_groups: int = Field(default=0,
                          ge=0,
                          description="Число групп после объединения.")
    min_expected: float | None = Field(
        default=None,
        gt=0,
        description="Порог объединения, применённый при расчёте.",
    )

    @model_validator(mode="after")
    def _check_lengths(self) -> "TheoreticalFreqs":
        """Проверяет согласованность наблюдаемых и ожидаемых частот.

        Returns:
            TheoreticalFreqs: та же модель, если инварианты выполнены.

        Raises:
            ValueError: если длины не совпадают или частоты отрицательны.
        """
        if len(self.observed) != len(self.expected):
            raise ValueError("длины observed и expected должны совпадать")
        if any(item < 0
               for item in self.observed) or any(item < 0
                                                 for item in self.expected):
            raise ValueError("частоты не могут быть отрицательными")
        return self


TheoreticalDistribution = TheoreticalCDF
"""Псевдоним ``TheoreticalCDF`` (обратная совместимость имени)."""

__all__ = [
    "DistributionFamily",
    "MergedBins",
    "ParameterEstimates",
    "TheoreticalCDF",
    "TheoreticalDistribution",
    "TheoreticalFreqs",
    "TheoreticalProbs",
]
