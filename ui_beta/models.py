from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from core.enums import BinningRule, CriterionId, DistributionId


@dataclass(frozen=True, slots=True)
class ConfigInput:
    title: str
    seed: int
    theta: float
    binning_rule: BinningRule
    max_bins: int


@dataclass(frozen=True, slots=True)
class AnalysisOptions:
    families: tuple[DistributionId, ...]
    criteria: tuple[CriterionId, ...]


@dataclass(frozen=True, slots=True)
class AnalysisRequest:
    source: Path
    config: ConfigInput | None
    options: AnalysisOptions
