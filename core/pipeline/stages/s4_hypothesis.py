"""S4 ``hypothesis`` (CP4): фиксированный перечень законов, автоотбор и ручной выбор."""

from __future__ import annotations

import logging
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from core.domain.control import ControlPoint, FieldSpec
from core.domain.hypothesis import HypothesisSelection
from core.domain.results import StageError, StageResult
from core.domain.session import SessionState
from core.distributions.heuristics import suggest_candidates
from core.enums import DistributionId, FieldType, StageId
from core.pipeline.graph import DEPENDENCIES
from core.pipeline.stage import StageSpec

logger = logging.getLogger(__name__)


class S4Params(BaseModel):
    """Параметры CP4: отобранные законы и способ отбора."""

    model_config = ConfigDict(extra="forbid")

    families: list[DistributionId] | None = Field(
        default=None, description="Законы, отобранные для оценки параметров.")
    mode: Literal["auto", "manual", "hybrid"] | None = Field(
        default=None, description="Способ отбора кандидатов.")

    @field_validator("families")
    @classmethod
    def _check_unique(
            cls,
            value: list[DistributionId] | None) -> list[DistributionId] | None:
        """Проверяет отсутствие дубликатов в отобранных законах.

        Args:
            value: список законов.

        Returns:
            list[DistributionId] | None: исходный список.

        Raises:
            ValueError: при дубликатах.
        """
        if value is not None and len(set(value)) != len(value):
            raise ValueError("families содержит дубликаты")
        return value


def validate(state: SessionState) -> list[StageError]:
    """Проверяет предусловия S4.

    Args:
        state: состояние сессии.

    Returns:
        list[StageError]: проблемы данных (пустой список при готовности).
    """
    errors: list[StageError] = []
    if state.variation is None or not state.variation.values:
        errors.append(
            StageError(
                code="missing_variation",
                message="S4 требует вариационный ряд (S2)",
                stage_id=StageId.S4,
            ))
    if state.dataset is not None:
        minimum = state.config.computation.min_sample_size
        if state.dataset.n < minimum:
            errors.append(
                StageError(
                    code="sample_too_small",
                    message=
                    f"нужно не менее {minimum} наблюдений, получено {state.dataset.n}",
                    stage_id=StageId.S4,
                ))
    return errors


def describe_control_point(state: SessionState) -> ControlPoint:
    """Описывает CP4 — выбор семейств распределения.

    Args:
        state: состояние сессии.

    Returns:
        ControlPoint: CP со стадией ``S4``.
    """
    selection = state.hypothesis
    selected = [dist.value for dist in selection.selected
                ] if selection is not None else []
    mode = selection.mode if selection is not None else "auto"
    return ControlPoint(
        stage_id=StageId.S4,
        title="CP4",
        description=
        "Выбор законов-кандидатов: автоотбор по эвристикам или вручную.",
        fields=[
            FieldSpec(
                name="families",
                type=FieldType.MULTI_ENUM,
                required=False,
                choices=[dist.value for dist in DistributionId],
                default=selected,
                multiple=True,
                description="Законы для оценки параметров.",
            ),
            FieldSpec(
                name="mode",
                type=FieldType.ENUM,
                required=False,
                choices=["auto", "manual", "hybrid"],
                default=mode,
                description="Способ отбора кандидатов.",
            ),
        ],
        defaults={
            "families": selected,
            "mode": mode
        },
        validators=["families non_empty", "для fisher выдаётся warning"],
        preview_artifacts=["heuristics_table"],
        required=state.config.control_points.is_required(StageId.S4),
        allow_skip=state.config.control_points.allow_skip,
    )


def run(state: SessionState, params: S4Params) -> StageResult:
    """Формирует список кандидатов-законов и фиксирует выбранные.

    Пустой ``params.families`` (``[]`` или ``None``) трактуется как «не переопределяем»:
    запускаются эвристики, ``mode="auto"`` (§5.18).

    Args:
        state: состояние сессии (мутируется: ``hypothesis``).
        params: параметры CP4.

    Returns:
        StageResult: ``outputs`` с ``hypothesis``, ``candidates``, ``selected``, ``heuristics``.
    """
    candidates = suggest_candidates(state)
    if not candidates:
        return StageResult.failure(
            StageId.S4,
            [
                StageError(
                    code="no_candidates",
                    message="недостаточно данных для отбора кандидатов",
                    stage_id=StageId.S4,
                )
            ],
            revision=0,
        )

    warnings: list[str] = []
    if params.families:  # fix: пустой список — это «не переопределяем» (§5.18)
        selected = list(dict.fromkeys(params.families))
        mode = params.mode or "manual"
    else:
        selected = [
            candidate.distribution for candidate in candidates
            if candidate.included
        ]
        mode = params.mode or "auto"

    if not selected:
        logger.info("S4: эвристики не дали ни одного кандидата")
        return StageResult.failure(
            StageId.S4,
            [
                StageError(
                    code="empty_selection",
                    message=
                    "эвристики не отобрали ни одного закона; задайте families вручную",
                    field="families",
                    stage_id=StageId.S4,
                )
            ],
            revision=0,
        )

    selection = HypothesisSelection(
        candidates=candidates,
        selected=selected,
        mode=mode,
        notes="; ".join(reason for candidate in candidates
                        if candidate.included
                        for reason in candidate.reasons[:1]),
    )
    state.hypothesis = selection
    logger.debug("S4: выбрано %d законов (%s)", len(selected), mode)

    return StageResult.success(
        StageId.S4,
        outputs={
            "hypothesis":
            selection,
            "candidates":
            [candidate.model_dump(mode="json") for candidate in candidates],
            "selected": [dist.value for dist in selected],
            "heuristics": {
                candidate.distribution.value: candidate.score
                for candidate in candidates
            },
        },
        revision=0,
        input_hash="",
        params_hash="",
        warnings=warnings,
    )


SPEC = StageSpec(
    stage_id=StageId.S4,
    depends_on=DEPENDENCIES[StageId.S4],
    params_model=S4Params,
    fn=run,
    control_point=describe_control_point,
    validate=validate,
    requires_control_point=True,
)

__all__ = ["SPEC", "S4Params", "describe_control_point", "run", "validate"]
