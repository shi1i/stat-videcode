"""Доменный слой: pydantic v2 модели и перечисления.

Публичный реэкспорт: ``from core.domain import Config, SessionState, …``.
Модуль не выполняет I/O, не зависит от scipy/numpy и от остальных слоёв ядра.
"""

from __future__ import annotations

from core.domain.config import (
    AutomationConfig,
    ComputationConfig,
    Config,
    ControlPointConfig,
    LoggingConfig,
    VisualizationConfig,
)
from core.domain.control import ControlPoint, FieldSpec
from core.domain.criteria import (
    ComparisonRow,
    ComparisonTable,
    CriteriaResult,
    CriteriaSettings,
)
from core.domain.dataset import DataContext, Dataset, ValidationReport
from core.domain.distributions import (
    DistributionFamily,
    MergedBins,
    ParameterEstimates,
    TheoreticalCDF,
    TheoreticalDistribution,
    TheoreticalFreqs,
    TheoreticalProbs,
)
from core.domain.enums import (
    ArtifactKind,
    BinningRule,
    CriterionId,
    DatasetSource,
    Decision,
    DistributionId,
    DistributionKind,
    FieldType,
    ReportFormat,
    SelectionRule,
    StageId,
    StageStatus,
    TailMerging,
    VariableType,
)
from core.domain.hypothesis import HypothesisCandidate, HypothesisSelection
from core.domain.report import Report, ReportSection
from core.domain.results import Artifact, StageError, StageResult
from core.domain.session import SessionState
from core.domain.variation import BinningSpec, EDF, Histogram, VariationSeries

__all__ = [
    # config
    "AutomationConfig",
    "ComputationConfig",
    "Config",
    "ControlPointConfig",
    "LoggingConfig",
    "VisualizationConfig",
    # control
    "ControlPoint",
    "FieldSpec",
    # criteria
    "ComparisonRow",
    "ComparisonTable",
    "CriteriaResult",
    "CriteriaSettings",
    # data
    "DataContext",
    "Dataset",
    "ValidationReport",
    # distributions
    "DistributionFamily",
    "MergedBins",
    "ParameterEstimates",
    "TheoreticalCDF",
    "TheoreticalDistribution",
    "TheoreticalFreqs",
    "TheoreticalProbs",
    # hypothesis
    "HypothesisCandidate",
    "HypothesisSelection",
    # report
    "Report",
    "ReportSection",
    # results
    "Artifact",
    "StageError",
    "StageResult",
    # session
    "SessionState",
    # variation
    "BinningSpec",
    "EDF",
    "Histogram",
    "VariationSeries",
    # enums
    "ArtifactKind",
    "BinningRule",
    "CriterionId",
    "DatasetSource",
    "Decision",
    "DistributionId",
    "DistributionKind",
    "FieldType",
    "ReportFormat",
    "SelectionRule",
    "StageId",
    "StageStatus",
    "TailMerging",
    "VariableType",
]
