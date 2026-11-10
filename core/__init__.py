# core/__init__.py
"""Headless-ядро статистического анализа эмпирических данных (без UI)."""

from __future__ import annotations

__version__ = "0.1.0"

from core.domain import Config, ControlPoint, FieldSpec, SessionState, StageResult
from core.enums import CriterionId, DistributionId, StageId, StageStatus

# ``Session`` появится в ``core.pipeline.session`` (следующий слой) и будет
# реэкспортирован здесь же без изменения публичных имён.

__all__ = [
    "__version__",
    # domain
    "Config",
    "ControlPoint",
    "FieldSpec",
    "SessionState",
    "StageResult",
    # enums
    "CriterionId",
    "DistributionId",
    "StageId",
    "StageStatus",
]
