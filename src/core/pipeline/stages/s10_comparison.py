"""S10 ``comparison`` (CP6): таблица сравнения и выбор лучшего закона."""

from __future__ import annotations

import logging

from pydantic import BaseModel, ConfigDict, Field

from core.criteria.comparison import build_table, select_best
from core.domain.control import ControlPoint, FieldSpec
from core.domain.results import StageError, StageResult
from core.domain.session import SessionState
from core.enums import DistributionId, FieldType, SelectionRule, StageId
from core.pipeline.graph import DEPENDENCIES
from core.pipeline.stage import StageSpec

logger = logging.getLogger(__name__)


class S10Params(BaseModel):
    """Параметры CP6: правило выбора и (опционально) ручной выбор закона."""

    model_config = ConfigDict(extra="forbid")

    best: DistributionId | None = Field(default=None,
                                        description="Ручной выбор закона.")
    rule: SelectionRule | None = Field(
        default=None, description="Правило выбора лучшего закона.")
    rationale: str | None = Field(default=None,
                                  description="Обоснование выбора.")


def _auto_rationale(state: SessionState, best: DistributionId | None,
                    rule: SelectionRule) -> str:
    """Формирует обоснование выбора по таблице сравнения.

    Args:
        state: состояние сессии.
        best: выбранный закон.
        rule: применённое правило выбора.

    Returns:
        str: текст обоснования для отчёта.
    """
    table = state.comparison
    if best is None or table is None:
        return "выбор не сделан: нет применимых результатов критериев"
    row = next((item for item in table.rows if item.distribution is best),
               None)
    if row is None:
        return f"выбран {best.value} (правило: {rule.value})"
    parts = [f"правило: {rule.title}"]
    if row.best_p_value is not None:
        parts.append(f"max p-value = {row.best_p_value:.4g}")
    if row.min_statistic is not None:
        parts.append(f"min статистика = {row.min_statistic:.4g}")
    parts.append(
        f"применимых критериев: {sum(1 for item in row.results if item.applicable)}"
    )
    return f"выбран {best.value}: " + ", ".join(parts)


def validate(state: SessionState) -> list[StageError]:
    """Проверяет предусловия S10.

    Args:
        state: состояние сессии.

    Returns:
        list[StageError]: проблемы зависимостей.
    """
    errors: list[StageError] = []
    if not state.criteria_results:
        errors.append(
            StageError(
                code="missing_criteria_results",
                message="S10 требует результаты критериев (S9)",
                stage_id=StageId.S10,
            ))
    return errors


def describe_control_point(state: SessionState) -> ControlPoint:
    """Описывает CP6 — выбор лучшего закона.

    Args:
        state: состояние сессии.

    Returns:
        ControlPoint: CP со стадией ``S10``.
    """
    current_rule = state.comparison.rule if state.comparison is not None else SelectionRule.MAX_PVALUE
    selected = state.selected
    defaults: dict[str, object] = {
        "rule": current_rule.value,
        "rationale": state.rationale
    }
    if selected is not None:
        defaults["best"] = selected.value
    return ControlPoint(
        stage_id=StageId.S10,
        title="CP6",
        description=
        "Сравнение законов и выбор лучшего (max p-value, min статистика или вручную).",
        fields=[
            FieldSpec(
                name="rule",
                type=FieldType.ENUM,
                required=False,
                choices=[rule.value for rule in SelectionRule],
                default=current_rule.value,
                description="Правило выбора лучшего закона.",
            ),
            FieldSpec(
                name="best",
                type=FieldType.ENUM,
                required=False,
                choices=[dist.value for dist in DistributionId],
                default=selected.value if selected is not None else None,
                description="Ручной выбор закона (override правила).",
            ),
            FieldSpec(
                name="rationale",
                type=FieldType.STRING,
                required=False,
                default=state.rationale,
                description="Обоснование выбора.",
            ),
        ],
        defaults=defaults,
        validators=["выбор согласован с таблицей сравнения"],
        preview_artifacts=["comparison_table"],
        required=state.config.control_points.is_required(StageId.S10),
        allow_skip=state.config.control_points.allow_skip,
    )


def run(state: SessionState, params: S10Params) -> StageResult:
    """Строит таблицу сравнения и выбирает лучший закон.

    Args:
        state: состояние сессии (мутируется: ``comparison``, ``selected``, ``rationale``).
        params: параметры CP6.

    Returns:
        StageResult: ``outputs`` с ``comparison``, ``selected``, ``rationale``.
    """
    if not state.criteria_results:
        return StageResult.failure(
            StageId.S10,
            [
                StageError(
                    code="missing_criteria_results",
                    message="нет результатов критериев (S9)",
                    stage_id=StageId.S10,
                )
            ],
            revision=0,
        )

    table = build_table(state.criteria_results)
    rule = params.rule or table.rule
    auto_best = select_best(table.model_copy(update={"rule": rule}), rule)
    best = params.best or auto_best
    warnings: list[str] = []

    if best is None:
        warnings.append(
            "правило не дало победителя: все законы отклонены или неприменимы")
    if params.best is not None and auto_best is not None and params.best is not auto_best:
        warnings.append(
            f"ручной выбор {params.best.value} расходится с правилом ({auto_best.value})"
        )

    rationale = params.rationale or _auto_rationale(
        state.model_copy(update={"comparison": table}), best, rule)
    table = table.model_copy(update={
        "rule": rule,
        "best": best,
        "rationale": rationale
    })

    state.comparison = table
    state.selected = best
    state.rationale = rationale

    if best is None:
        return StageResult.failure(
            StageId.S10,
            [
                StageError(
                    code="no_winner",
                    message="не удалось выбрать лучший закон",
                    field="best",
                    stage_id=StageId.S10,
                )
            ],
            revision=0,
            warnings=warnings,
        )

    logger.debug("S10: выбран %s (правило %s)", best.value, rule.value)
    return StageResult.success(
        StageId.S10,
        outputs={
            "comparison": table,
            "selected": best,
            "rationale": rationale
        },
        revision=0,
        input_hash="",
        params_hash="",
        warnings=warnings,
    )


SPEC = StageSpec(
    stage_id=StageId.S10,
    depends_on=DEPENDENCIES[StageId.S10],
    params_model=S10Params,
    fn=run,
    control_point=describe_control_point,
    validate=validate,
    requires_control_point=True,
)

__all__ = ["SPEC", "S10Params", "describe_control_point", "run", "validate"]
