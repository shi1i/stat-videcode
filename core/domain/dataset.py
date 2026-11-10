"""Данные и их контекст: Dataset, DataContext, ValidationReport."""

from __future__ import annotations

import math
from typing import Sequence

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from core.domain.results import StageError
from core.enums import DatasetSource, DistributionId, VariableType


class Dataset(BaseModel):
    """Наблюдения и метаданные источника; ``values`` — только конечные числа."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(default="data",
                      min_length=1,
                      max_length=200,
                      description="Имя набора данных.")
    variable_name: str | None = Field(
        default=None, description="Имя анализируемой переменной.")
    values: list[float] = Field(
        default_factory=list,
        description=
        "Наблюдения по возрастанию как пришли из источника (NaN/None уже отфильтрованы).",
    )
    source: DatasetSource = Field(default=DatasetSource.LIST,
                                  description="Источник данных.")
    source_path: str | None = Field(
        default=None, description="Путь к файлу-источнику, если был.")
    missing_count: int = Field(
        default=0,
        ge=0,
        description="Сколько пропусков было отброшено при загрузке.",
    )

    @field_validator("values")
    @classmethod
    def _check_finite(cls, value: list[float]) -> list[float]:
        """Проверяет, что все значения конечны.

        Args:
            value: список наблюдений.

        Returns:
            list[float]: исходный список.

        Raises:
            ValueError: если встретились NaN или ±Inf (фильтрация — задача слоя io).
        """
        for idx, item in enumerate(value):
            if not math.isfinite(item):
                raise ValueError(
                    f"values[{idx}] не является конечным числом; отфильтруйте пропуски в слое io"
                )
        return value

    @property
    def n(self) -> int:
        """Число наблюдений.

        Returns:
            int: длина ``values``.
        """
        return len(self.values)

    @classmethod
    def from_values(
        cls,
        values: Sequence[float],
        *,
        name: str = "data",
        source: DatasetSource = DatasetSource.LIST,
        variable_name: str | None = None,
        missing_count: int = 0,
        source_path: str | None = None,
    ) -> "Dataset":
        """Создаёт набор данных из последовательности значений.

        Args:
            values: наблюдения.
            name: имя набора данных.
            source: источник данных.
            variable_name: имя переменной.
            missing_count: число отброшенных пропусков.
            source_path: путь к файлу-источнику.

        Returns:
            Dataset: провалидированный набор данных.
        """
        return cls(
            name=name,
            variable_name=variable_name,
            values=[float(item) for item in values],
            source=source,
            source_path=source_path,
            missing_count=missing_count,
        )


class DataContext(BaseModel):
    """Смысловой контекст: тип величины, единицы, ограничения, априорные сведения."""

    model_config = ConfigDict(extra="forbid")

    variable_type: VariableType = Field(
        default=VariableType.CONTINUOUS,
        description="Тип исследуемой величины.",
    )
    variable_name: str | None = Field(default=None,
                                      description="Имя переменной для отчёта.")
    units: str | None = Field(default=None, description="Единицы измерения.")
    lower_bound: float | None = Field(
        default=None, description="Теоретическая нижняя граница значений.")
    upper_bound: float | None = Field(
        default=None, description="Теоретическая верхняя граница значений.")
    integer_only: bool | None = Field(
        default=None,
        description=
        "Требовать целочисленности; None → выводится из variable_type.",
    )
    prior_families: list[DistributionId] = Field(
        default_factory=list,
        description="Априорно ожидаемые законы распределения.",
    )
    prior_notes: str = Field(
        default="", description="Априорные сведения и допущения (текст).")
    source_description: str = Field(default="",
                                    description="Как и когда получены данные.")

    @model_validator(mode="after")
    def _check_bounds(self) -> "DataContext":
        """Проверяет корректность объявленных границ.

        Returns:
            DataContext: та же модель, если инварианты выполнены.

        Raises:
            ValueError: если нижняя граница не меньше верхней.
        """
        if (self.lower_bound is not None and self.upper_bound is not None
                and self.lower_bound >= self.upper_bound):
            raise ValueError("lower_bound должен быть меньше upper_bound")
        return self

    @property
    def is_discrete(self) -> bool:
        """Признак дискретности величины.

        Returns:
            bool: ``True``, если ``variable_type=discrete`` или ``integer_only=True``.
        """
        return self.variable_type is VariableType.DISCRETE or self.integer_only is True


class ValidationReport(BaseModel):
    """Результат проверки данных: пропуски, выбросы, нарушение ограничений, размер."""

    model_config = ConfigDict(extra="forbid")

    n_total: int = Field(default=0,
                         ge=0,
                         description="Сколько значений пришло из источника.")
    n_used: int = Field(default=0,
                        ge=0,
                        description="Сколько значений пригодно к анализу.")
    n_missing: int = Field(default=0, ge=0, description="Число пропусков.")
    n_outliers: int = Field(default=0,
                            ge=0,
                            description="Число значений за порогом |z|.")
    n_non_integer: int = Field(
        default=0,
        ge=0,
        description="Нецелых значений (для дискретных данных).")
    n_negative: int = Field(
        default=0,
        ge=0,
        description="Отрицательных значений (для дискретных данных).")
    min_value: float | None = Field(default=None,
                                    description="Минимум по пригодным данным.")
    max_value: float | None = Field(
        default=None, description="Максимум по пригодным данным.")
    issues: list[StageError] = Field(
        default_factory=list,
        description="Блокирующие проблемы данных.",
    )
    warnings: list[str] = Field(default_factory=list,
                                description="Некритичные замечания.")

    @property
    def ok(self) -> bool:
        """Признак отсутствия блокирующих проблем.

        Returns:
            bool: ``True``, если ``issues`` пуст.
        """
        return not self.issues


__all__ = ["DataContext", "Dataset", "ValidationReport"]
