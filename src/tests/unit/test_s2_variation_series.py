"""S2: вариационный ряд, ранги, правила разбиения."""

from __future__ import annotations

from typing import Callable

import numpy as np
import pytest

from core.domain.config import Config
from core.domain.dataset import Dataset
from core.domain.session import SessionState
from core.enums import BinningRule, StageId, StageStatus
from core.pipeline.stages.s2_variation_series import S2Params, run, validate


def test_variation_sorted_with_ranks(
        make_state: Callable[..., SessionState],
        sample_normal: Callable[..., np.ndarray]) -> None:
    """Ряд отсортирован, ранги согласованы с n."""
    state = make_state(sample_normal(60))

    result = run(state, S2Params())

    assert result.status is StageStatus.DONE
    variation = state.variation
    assert variation is not None
    assert variation.values == sorted(variation.values)
    assert len(variation.ranks) == len(variation.values)
    assert variation.n == 60


@pytest.mark.parametrize(
    "rule", [BinningRule.STURGES, BinningRule.SCOTT, BinningRule.FD])
def test_binning_rule_matches_numpy(
    rule: BinningRule,
    sample_normal: Callable[..., np.ndarray],
) -> None:
    """Границы совпадают с numpy.histogram_bin_edges для того же правила."""
    config = Config.model_validate({
        "computation": {
            "binning_rule": rule.value
        },
        "yastremsky_theta": 0.5
    })
    state = SessionState(config=config)
    values = np.sort(sample_normal(80, 5))
    state.dataset = Dataset.from_values(values.tolist())

    result = run(state, S2Params())

    assert result.status is StageStatus.DONE
    expected = np.histogram_bin_edges(values,
                                      bins={
                                          "sturges": "sturges",
                                          "scott": "scott",
                                          "fd": "fd"
                                      }[rule.value])
    assert np.allclose(result.outputs["binning"]["bin_edges"], expected)


def test_discrete_binning_uses_unique_values(
        make_state: Callable[..., SessionState],
        sample_poisson: Callable[..., np.ndarray]) -> None:
    """Для дискретных данных разбиение — по уникальным значениям."""
    state = make_state(sample_poisson(60), discrete=True)

    result = run(state, S2Params())

    variation = state.variation
    assert variation is not None
    assert result.outputs["binning"]["rule"] == BinningRule.UNIQUE.value
    assert result.outputs["binning"]["n_bins"] == len(variation.unique_values)


def test_single_observation_has_zero_variance(
        make_state: Callable[..., SessionState]) -> None:
    """n=1 не падает: дисперсия 0, разбиение строится."""
    state = make_state([3.0])

    result = run(state, S2Params())

    assert result.status is StageStatus.DONE
    assert state.variation is not None
    assert state.variation.variance == 0.0


def test_identical_values_produce_zero_std(
        make_state: Callable[..., SessionState]) -> None:
    """Все значения одинаковы: std=0, ряд валиден."""
    state = make_state([5.0] * 20)

    result = run(state, S2Params())

    assert result.status is StageStatus.DONE
    assert state.variation is not None
    assert state.variation.std == 0.0
    assert state.variation.skewness is None


def test_empty_dataset_fails(make_state: Callable[..., SessionState]) -> None:
    """Пустой набор данных — ошибка стадии без исключения наружу."""
    state = make_state()

    result = run(state, S2Params())

    assert result.status is StageStatus.FAILED
    assert result.errors[0].code == "missing_dataset"
    assert validate(state) != []
