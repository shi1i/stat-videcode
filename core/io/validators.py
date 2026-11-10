from ttt.core.domain.config import Config
from ttt.core.domain.dataset import DataContext, Dataset
from ttt.core.domain.results import StageError


def validate_dataset(dataset: Dataset, context: DataContext | None,
                     config: Config) -> list[StageError]:
    """Размер, пропуски, выбросы, целочисленность/неотрицательность для дискретных."""


def validate_context(context: DataContext) -> list[StageError]:
    ...
