from __future__ import annotations

from pathlib import Path
from typing import Protocol

from core.domain.dataset import Dataset
from core.domain.variation import Histogram


class DataLoader(Protocol):
    def load(self, source: Path) -> Dataset:
        """Load CSV or JSON source."""


class ChartRenderer(Protocol):
    def render(self, histogram: Histogram, figure: object) -> None:
        """Render histogram into a matplotlib Figure."""
