from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from core.enums import BinningRule


@dataclass(frozen=True, slots=True)
class ConfigInput:
    title: str
    seed: int
    theta: float
    binning_rule: BinningRule
    max_bins: int


@dataclass(frozen=True, slots=True)
class AnalysisRequest:
    source: Path
    config: ConfigInput | None
