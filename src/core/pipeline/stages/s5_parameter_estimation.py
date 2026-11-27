"""S5 ``parameter_estimation`` (CP5): подгонка параметров через ``scipy.stats.fit``."""

from __future__ import annotations

import logging

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from core.domain.control import ControlPoint, FieldSpec
from core.domain.criteria import CriteriaSettings
from core.domain.results import StageError, StageResult
from core.domain.session import SessionState
from core.distributions.families import get_family
from core.distributions.fitting import fit_all
from core.enums import CriterionId, FieldType, StageId, TailMerging
from core.errors import errors_from_pydantic
from core.pipeline.graph import DEPENDENCIES
from core.pipeline.stage import StageSpec

logger = logging.getLogger(__name__)


class S59Params(BaseModel):
    """Общая база параметров CP5 для S5 (подгонка) и S9 (критерии)."""

    model_config = ConfigDict(extra="forbid")

    criteria: list[CriterionId] | None = Field(
        default=None, description="Критерии согласия.")
    alpha: float | None = Field(default=None,
                                gt=0,
                                lt=1,
                                description="Уровень значимости α.")
    min_expected: int | None = Field(default=None,
                                     ge=1,
                                     description="Порог объединения частот.")
    yastremsky_theta: float | None = Field(default=None,
                                           gt=0,
                                           description="θ Ястремского.")
    max_bins: int | None = Field(default=None,
                                 ge=2,
                                 le=200,
                                 description="Лимит интервалов.")
    merge_rule: TailMerging | None = Field(default=None,
                                           description="Правило объединения.")


class S5Params(S59Params):
    """Параметры CP5 для S5: те же поля, что у S9 (совместная точка)."""


def build_settings(state: SessionState, params: S59Params) -> CriteriaSettings:
    """Собирает ``CriteriaSettings`` из параметров CP5 и текущего состояния.

    Args:
        state: состояние сессии.
        params: параметры CP5 (любые поля могут быть ``None``).

    Returns:
        CriteriaSettings: согласованные настройки критериев.

    Raises:
        ValidationError: если итоговые значения несовместимы.
    """
    computation = state.config.computation
    base = state.criteria_settings
    defaults = {
        "criteria": [
            criterion.value
            for criterion in (base.criteria if base else
                              [CriterionId.PEARSON, CriterionId.KOLMOGOROV])
        ],
        "alpha":
        base.alpha if base else computation.alpha,
        "min_expected":
        base.min_expected if base else max(int(computation.min_expected), 1),
        "yastremsky_theta":
        (base.yastremsky_theta if base else
         (computation.yastremsky_theta or state.config.yastremsky_theta)),
        "max_bins":
        base.max_bins if base else computation.max_bins,
        "merge_rule":
        (base.merge_rule if base else TailMerging.TO_NEIGHBOUR).value,
    }
    merged = {**defaults, **params.model_dump(mode="json", exclude_none=True)}
    return CriteriaSettings.model_validate(merged)


def describe_control_point(state: SessionState) -> ControlPoint:
    """Описывает CP5 — критерии, α, порог объединения и θ (общая с S9).

    Args:
        state: состояние сессии.

    Returns:
        ControlPoint: CP со стадией ``S5``.
    """
    settings = state.criteria_settings
    computation = state.config.computation
    criteria = [c.value for c in settings.criteria
                ] if settings else [CriterionId.PEARSON.value]
    alpha = settings.alpha if settings else computation.alpha
    min_expected = settings.min_expected if settings else max(
        int(computation.min_expected), 1)
    theta = (settings.yastremsky_theta if settings else
             (computation.yastremsky_theta or state.config.yastremsky_theta))
    merge_rule = (settings.merge_rule
                  if settings else TailMerging.TO_NEIGHBOUR).value
    return ControlPoint(
        stage_id=StageId.S5,
        title="CP5",
        description=
        "Критерии, α, порог объединения редких интервалов и θ (общая с S9).",
        fields=[
            FieldSpec(
                name="criteria",
                type=FieldType.MULTI_ENUM,
                required=False,
                choices=[criterion.value for criterion in CriterionId],
                default=criteria,
                multiple=True,
                description="Критерии согласия.",
            ),
            FieldSpec(
                name="alpha",
                type=FieldType.FLOAT,
                required=False,
                default=alpha,
                range=(0.001, 0.999),
                description="Уровень значимости α.",
            ),
            FieldSpec(
                name="min_expected",
                type=FieldType.INTEGER,
                required=False,
                default=min_expected,
                range=(1.0, 100.0),
                description="Порог объединения редких интервалов.",
            ),
            FieldSpec(
                name="yastremsky_theta",
                type=FieldType.FLOAT,
                required=False,
                default=theta,
                range=(0.001, 10.0),
                description="θ критерия Ястремского.",
            ),
            FieldSpec(
                name="merge_rule",
                type=FieldType.ENUM,
                required=False,
                choices=[rule.value for rule in TailMerging],
                default=merge_rule,
                description="Правило объединения редких интервалов.",
            ),
        ],
        defaults={
            "criteria": criteria,
            "alpha": alpha,
            "min_expected": min_expected,
            "yastremsky_theta": theta,
            "merge_rule": merge_rule,
        },
        validators=[
            "criteria non_empty", "0 < alpha < 1", "min_expected >= 1",
            "theta > 0"
        ],
        preview_artifacts=["estimates_table", "fit_warnings"],
        required=state.config.control_points.is_required(StageId.S5),
        allow_skip=state.config.control_points.allow_skip,
    )


def validate(state: SessionState) -> list[StageError]:
    """Проверяет предусловия S5.

    Args:
        state: состояние сессии.

    Returns:
        list[StageError]: проблемы зависимостей и данных.
    """
    errors: list[StageError] = []
    if state.hypothesis is None or not state.hypothesis.selected:
        errors.append(
            StageError(
                code="missing_candidates",
                message="S5 требует отобранные законы (S4)",
                stage_id=StageId.S5,
            ))
    if state.dataset is None or not state.dataset.values:
        errors.append(
            StageError(
                code="missing_dataset",
                message="S5 требует загруженные данные (S1)",
                stage_id=StageId.S5,
            ))
    return errors


def run(state: SessionState, params: S5Params) -> StageResult:
    """Подгоняет параметры всех отобранных законов.

    Args:
        state: состояние сессии (мутируется: ``estimates``, ``criteria_settings``).
        params: параметры CP5.

    Returns:
        StageResult: ``outputs["estimates"]`` — оценки по законам.
    """
    if state.dataset is None or not state.dataset.values:
        return StageResult.failure(
            StageId.S5,
            [
                StageError(
                    code="missing_dataset",
                    message="нет данных для подгонки параметров",
                    stage_id=StageId.S5,
                )
            ],
            revision=0,
        )
    selection = state.hypothesis
    if selection is None or not selection.selected:
        return StageResult.failure(
            StageId.S5,
            [
                StageError(
                    code="missing_candidates",
                    message="не отобраны законы-кандидаты (S4)",
                    stage_id=StageId.S5,
                )
            ],
            revision=0,
        )

    try:
        settings = build_settings(state, params)
    except ValidationError as exc:
        return StageResult.failure(StageId.S5,
                                   errors_from_pydantic(exc,
                                                        stage_id=StageId.S5),
                                   revision=0)

    estimates = fit_all(
        [get_family(dist_id) for dist_id in selection.selected],
        state.dataset.values,
        config=state.config,
    )
    successful = {dist: est for dist, est in estimates.items() if est.success}
    state.estimates = estimates
    state.criteria_settings = settings

    warnings = [
        warning for est in estimates.values() for warning in est.warnings
    ]
    if not successful:
        return StageResult.failure(
            StageId.S5,
            [
                StageError(
                    code="fitting_failed",
                    message="ни один закон не удалось подогнать",
                    stage_id=StageId.S5,
                    details={
                        "distributions": [dist.value for dist in estimates]
                    },
                )
            ],
            revision=0,
            warnings=warnings,
        )

    logger.debug("S5: подогнано %d из %d законов", len(successful),
                 len(estimates))
    return StageResult.success(
        StageId.S5,
        outputs={"estimates": estimates},
        revision=0,
        input_hash="",
        params_hash="",
        warnings=warnings,
    )


SPEC = StageSpec(
    stage_id=StageId.S5,
    depends_on=DEPENDENCIES[StageId.S5],
    params_model=S5Params,
    fn=run,
    control_point=describe_control_point,
    validate=validate,
    requires_control_point=True,
)

__all__ = [
    "SPEC",
    "S59Params",
    "S5Params",
    "build_settings",
    "describe_control_point",
    "run",
    "validate",
]
