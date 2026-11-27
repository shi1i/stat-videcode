"""S3: ЭФР и гистограмма."""

from __future__ import annotations

from typing import Callable

import numpy as np

from core.domain.session import SessionState
from core.enums import StageStatus
from core.pipeline.stages.s2_variation_series import S2Params
from core.pipeline.stages.s2_variation_series import run as run_s2
from core.pipeline.stages.s3_edf_histogram import S3Params, run, validate


def test_edf_monotone_and_bounded(
        make_state: Callable[..., SessionState],
        sample_normal: Callable[..., np.ndarray]) -> None:
    """ЭФР не убывает и лежит в [0, 1]."""
    state = make_state(sample_normal(100))
    run_s2(state, S2Params())

    result = run(state, S3Params())

    assert result.status is StageStatus.DONE
    edf = state.edf
    assert edf is not None
    assert all(0.0 <= item <= 1.0 for item in edf.cdf)
    assert all(b >= a - 1e-12 for a, b in zip(edf.cdf, edf.cdf[1:]))
    assert edf.cdf[-1] == 1.0


def test_histogram_counts_sum_to_n(
        make_state: Callable[..., SessionState],
        sample_normal: Callable[..., np.ndarray]) -> None:
    """Сумма частот гистограммы равна объёму выборки."""
    state = make_state(sample_normal(90))
    run_s2(state, S2Params())

    run(state, S3Params())

    histogram = state.histogram
    assert histogram is not None
    assert sum(histogram.counts) == 90
    assert histogram.total == 90
    assert len(histogram.widths) == len(histogram.counts)


def test_manual_edges_are_respected(
        make_state: Callable[..., SessionState],
        sample_normal: Callable[..., np.ndarray]) -> None:
    """Ручные границы из CP3 используются как есть."""
    state = make_state(sample_normal(80))
    run_s2(state, S2Params())
    edges = [-4.0, -1.0, 0.0, 1.0, 4.0]

    result = run(state, S3Params(manual_bin_edges=edges,
                                 binning_rule="manual"))

    assert result.status is StageStatus.DONE
    assert np.allclose(result.outputs["histogram"].bin_edges, edges)


def test_discrete_edf_is_stepwise(
        make_state: Callable[..., SessionState],
        sample_poisson: Callable[..., np.ndarray]) -> None:
    """Для дискретных данных ЭФР ступенчата и построена по уникальным значениям."""
    state = make_state(sample_poisson(80), discrete=True)
    run_s2(state, S2Params())

    run(state, S3Params())

    edf = state.edf
    assert edf is not None
    assert edf.stepwise is True
    assert edf.x == state.variation.unique_values


def test_missing_variation_fails(
        make_state: Callable[..., SessionState]) -> None:
    """Без S2 стадия возвращает FAILED с кодом missing_variation."""
    state = make_state([1.0, 2.0, 3.0])

    result = run(state, S3Params())

    assert result.status is StageStatus.FAILED
    assert result.errors[0].code == "missing_variation"
    assert validate(state) != []
