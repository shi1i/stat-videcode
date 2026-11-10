from pathlib import Path
from typing import Any, Sequence

import numpy as np

from ttt.core.domain.config import Config
from ttt.core.domain.dataset import Dataset


def load_csv(path: str | Path,
             *,
             column: str | int | None = None,
             config: Config | None = None) -> Dataset:
    ...


def load_json(path: str | Path, *, key: str | None = None) -> Dataset:
    ...


def load_list(values: Sequence[float], *, name: str = "data") -> Dataset:
    ...


def load_ndarray(arr: np.ndarray) -> Dataset:
    ...


def load_any(source: Any, *, config: Config | None = None) -> Dataset:
    """Диспетчер: путь → CSV/JSON по расширению, list/ndarray → напрямую."""


def parse_values(raw: Sequence[Any]) -> list[float]:
    """Строки/смешанные значения → float; пропуски отбрасываются, их число возвращается в Dataset."""
