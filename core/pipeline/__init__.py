"""Слой конвейера: граф стадий, хэширование, реестр, инвалидация, ``Session``."""

from __future__ import annotations

from core.pipeline.graph import (
    DEPENDENCIES,
    ORDER,
    downstream,
    initial_statuses,
    next_stage,
    upstream,
)
from core.pipeline.hashing import canonical_json, compute_input_hash, compute_params_hash
from core.pipeline.invalidation import (
    can_reuse,
    invalidate_from,
    invalidate_incompatible,
    reset_stale,
)
from core.pipeline.registry import (
    STAGES,
    STAGE_SPECS,
    as_stage,
    get_spec,
    get_stage,
    params_model,
    register,
)
from core.pipeline.stage import (
    ControlPointFn,
    FunctionStage,
    Stage,
    StageFn,
    StageSpec,
    ValidateFn,
)

# Импорт Session после реестра; сам реестр заполняется импортом stages ниже.
from core.pipeline.session import Session

# Заполняет STAGE_SPECS/STAGES — должен идти последним.
from core.pipeline import stages as _stages  # noqa: F401  (побочный эффект регистрации)

__all__ = [
    "DEPENDENCIES",
    "ORDER",
    "STAGE_SPECS",
    "STAGES",
    "ControlPointFn",
    "FunctionStage",
    "Session",
    "Stage",
    "StageFn",
    "StageSpec",
    "ValidateFn",
    "as_stage",
    "can_reuse",
    "canonical_json",
    "compute_input_hash",
    "compute_params_hash",
    "downstream",
    "get_spec",
    "get_stage",
    "initial_statuses",
    "invalidate_from",
    "invalidate_incompatible",
    "next_stage",
    "params_model",
    "register",
    "reset_stale",
    "upstream",
]