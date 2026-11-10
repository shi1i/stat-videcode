from typing import Sequence

from pydantic import BaseModel

from ttt.core.domain.config import Config
from ttt.core.enums import DatasetSource


class Dataset(BaseModel):
    """Наблюдения + метаданные источника; values — только числа, NaN отфильтрован."""

    @property
    def n(self) -> int:
        ...

    @classmethod
    def from_values(cls,
                    values: Sequence[float],
                    *,
                    name: str = "data",
                    source: DatasetSource = DatasetSource.LIST) -> Dataset:
        ...


class DataContext(BaseModel):
    """Смысловой контекст: тип величины, единицы, ограничения, априорные сведения."""


class ValidationReport(BaseModel):
    """Результат проверки данных: пропуски, выбросы, нарушение ограничений, размер."""

    @property
    def ok(self) -> bool:
        ...


def build_validation_report(dataset: Dataset, context: DataContext | None,
                            config: Config) -> ValidationReport:
    ...
