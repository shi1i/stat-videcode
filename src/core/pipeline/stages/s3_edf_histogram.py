"""S3 ``edf_histogram`` (CP3): ЭФР и гистограмма, настройки разбиения."""

from __future__ import annotations

import logging
import math

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from core.domain.control import ControlPoint, FieldSpec
from core.domain.results import StageError, StageResult
from core.domain.session import SessionState
from core.domain.variation import EDF, Histogram
from core.enums import BinningRule, FieldType, StageId
from core.pipeline.graph import DEPENDENCIES
from core.pipeline.stage import StageSpec

logger = logging.getLogger(__name__)


class S3Params(BaseModel):
    """Параметры CP3: правило разбиения, ручные границы, лимит интервалов, масштаб."""

    model_config = ConfigDict(extra="forbid")

    binning_rule: BinningRule | None = Field(default=None,
                                             description="Правило разбиения.")
    manual_bin_edges: list[float] | None = Field(
        default=None,
        description="Явные границы интервалов (для rule=manual).")
    max_bins: int | None = Field(default=None,
                                 ge=2,
                                 le=200,
                                 description="Лимит интервалов.")
    scale: str | None = Field(default=None,
                              description="Масштаб графиков: linear/log.")


def _edges(values: np.ndarray, state: SessionState,
           params: S3Params) -> tuple[np.ndarray, BinningRule]:
    """Определяет границы интервалов с учётом параметров CP3.

    Args:
        values: отсортированные наблюдения.
        state: состояние сессии.
        params: параметры CP3.

    Returns:
        tuple[np.ndarray, BinningRule]: границы интервалов и применённое правило.
    """
    computation = state.config.computation
    rule = params.binning_rule or computation.binning_rule
    manual = params.manual_bin_edges or computation.manual_bin_edges
    max_bins = params.max_bins or computation.max_bins

    if rule is BinningRule.MANUAL and manual:
        edges = np.asarray(sorted(float(item) for item in manual), dtype=float)
        if edges.size >= 2 and np.all(np.diff(edges) > 0):
            return edges, BinningRule.MANUAL
        logger.warning("S3: manual_bin_edges некорректны, использую Sturges")

    bins: int | str = {
        BinningRule.STURGES: "sturges",
        BinningRule.SCOTT: "scott",
        BinningRule.FD: "fd",
    }.get(rule, "sturges")
    edges = np.histogram_bin_edges(values, bins=bins)
    if edges.size - 1 > max_bins:
        edges = np.histogram_bin_edges(values, bins=int(max_bins))
    return edges, rule if rule is not BinningRule.MANUAL else BinningRule.STURGES


def _edf(values: np.ndarray, counts: np.ndarray, unique: np.ndarray,
         discrete: bool, max_points: int) -> EDF:
    """Строит эмпирическую функцию распределения.

    Args:
        values: отсортированные наблюдения.
        counts: частоты уникальных значений.
        unique: уникальные значения.
        discrete: ступенчатая ли ЭФР.
        max_points: лимит точек на графике.

    Returns:
        EDF: узлы и значения ЭФР.
    """
    n = int(values.size)
    if discrete:
        cumulative = np.cumsum(counts) / n
        return EDF(
            x=[float(item) for item in unique],
            cdf=[float(item) for item in cumulative],
            stepwise=True,
            total=n,
        )

    step = max(1, math.ceil(n / max(max_points, 2)))
    sample = values[::step]
    positions = np.arange(1, n + 1, step, dtype=float)
    return EDF(
        x=[float(item) for item in sample],
        cdf=[float(item) for item in positions / n],
        stepwise=False,
        total=n,
    )


def validate(state: SessionState) -> list[StageError]:
    """Проверяет предусловия S3.

    Args:
        state: состояние сессии.

    Returns:
        list[StageError]: проблемы зависимостей.
    """
    errors: list[StageError] = []
    if state.variation is None or not state.variation.values:
        errors.append(
            StageError(
                code="missing_variation",
                message="S3 требует вариационный ряд (S2)",
                stage_id=StageId.S3,
            ))
    return errors


def describe_control_point(state: SessionState) -> ControlPoint:
    """Описывает CP3 — просмотр ЭФР/гистограммы и правка разбиения.

    Args:
        state: состояние сессии.

    Returns:
        ControlPoint: CP со стадией ``S3``.
    """
    computation = state.config.computation
    default_rule = state.histogram.rule if state.histogram is not None else computation.binning_rule
    return ControlPoint(
        stage_id=StageId.S3,
        title="CP3",
        description=
        "Просмотр ЭФР и гистограммы, настройка разбиения и перезапуск S3.",
        fields=[
            FieldSpec(
                name="binning_rule",
                type=FieldType.ENUM,
                required=False,
                choices=[rule.value for rule in BinningRule],
                default=default_rule.value,
                description="Правило разбиения на интервалы.",
            ),
            FieldSpec(
                name="manual_bin_edges",
                type=FieldType.ARRAY,
                required=False,
                items=FieldSpec(name="edge",
                                type=FieldType.FLOAT,
                                required=True),
                default=computation.manual_bin_edges,
                description="Явные границы интервалов (rule=manual).",
            ),
            FieldSpec(
                name="max_bins",
                type=FieldType.INTEGER,
                required=False,
                default=computation.max_bins,
                range=(2.0, 200.0),
                description="Верхняя граница числа интервалов.",
            ),
            FieldSpec(
                name="scale",
                type=FieldType.ENUM,
                required=False,
                choices=["linear", "log"],
                default="linear",
                description="Масштаб графиков.",
            ),
        ],
        defaults={
            "binning_rule": default_rule.value,
            "max_bins": computation.max_bins,
            "scale": "linear",
        },
        validators=["max_bins in [2, 200]", "manual_bin_edges возрастают"],
        preview_artifacts=["edf", "histogram"],
        required=state.config.control_points.is_required(StageId.S3),
        allow_skip=state.config.control_points.allow_skip,
    )


def run(state: SessionState, params: S3Params) -> StageResult:
    """Строит ЭФР и гистограмму по вариационному ряду.

    Args:
        state: состояние сессии (мутируется: ``edf``, ``histogram``).
        params: параметры CP3.

    Returns:
        StageResult: ``outputs`` с ``edf`` и ``histogram``.
    """
    variation = state.variation
    if variation is None or not variation.values:
        return StageResult.failure(
            StageId.S3,
            [
                StageError(
                    code="missing_variation",
                    message="нет вариационного ряда (S2)",
                    stage_id=StageId.S3,
                )
            ],
            revision=0,
        )

    values = np.asarray(variation.values, dtype=float)
    n = int(values.size)
    edges, rule = _edges(values, state, params)
    if edges.size < 2 or not np.all(np.diff(edges) > 0):
        return StageResult.failure(
            StageId.S3,
            [
                StageError(
                    code="invalid_binning",
                    message=
                    "не удалось построить возрастающие границы интервалов",
                    field="binning_rule",
                    stage_id=StageId.S3,
                )
            ],
            revision=0,
        )

    counts, _ = np.histogram(values, bins=edges)
    widths = np.diff(edges)
    density = [
        float(count) / (n * float(width)) if width > 0 and n else 0.0
        for count, width in zip(counts, widths)
    ]
    histogram = Histogram(
        bin_edges=[float(item) for item in edges],
        counts=[int(item) for item in counts],
        density=density,
        widths=[float(item) for item in widths],
        total=n,
        rule=rule,
        relative=False,
    )
    edf = _edf(
        values,
        np.asarray(variation.counts, dtype=int),
        np.asarray(variation.unique_values, dtype=float),
        variation.is_discrete,
        state.config.visualization.max_plot_points,
    )

    state.edf = edf
    state.histogram = histogram
    logger.debug("S3: интервалов=%d, точек ЭФР=%d", len(counts), len(edf.x))
    return StageResult.success(
        StageId.S3,
        outputs={
            "edf": edf,
            "histogram": histogram
        },
        revision=0,
        input_hash="",
        params_hash="",
    )


SPEC = StageSpec(
    stage_id=StageId.S3,
    depends_on=DEPENDENCIES[StageId.S3],
    params_model=S3Params,
    fn=run,
    control_point=describe_control_point,
    validate=validate,
    requires_control_point=True,
)

__all__ = ["SPEC", "S3Params", "describe_control_point", "run", "validate"]
