"""Граничные случаи: малая выборка, одинаковые значения, редкие интервалы, α вне (0,1)."""

from __future__ import annotations

from typing import Callable

import pytest
from pydantic import ValidationError

from core.domain.config import Config
from core.domain.criteria import CriteriaSettings
from core.domain.dataset import Dataset
from core.domain.session import SessionState
from core.distributions.freqs import merge_rare_intervals
from core.enums import CriterionId, StageStatus, TailMerging
from core.io.validators import validate_dataset
from core.pipeline.stages.s2_variation_series import S2Params
from core.pipeline.stages.s2_variation_series import run as run_s2


def test_small_sample_reported_by_validator() -> None:
    """n < min_sample_size попадает в ошибки валидации."""
    config = Config()
    dataset = Dataset.from_values([1.0, 2.0, 3.0])

    errors = validate_dataset(dataset, None, config)

    assert any(error.code == "sample_too_small" for error in errors)


def test_identical_values_yield_zero_spread(
        make_state: Callable[..., SessionState]) -> None:
    """Все значения одинаковы: ряд строится, std=0, эксцесс/асимметрия отсутствуют."""
    state = make_state([7.0] * 15)

    result = run_s2(state, S2Params())

    assert result.status is StageStatus.DONE
    variation = state.variation
    assert variation is not None
    assert variation.std == 0.0
    assert variation.variance == 0.0
    assert variation.kurtosis is None


def test_rare_intervals_are_merged() -> None:
    """Объединение редких интервалов обязательно срабатывает на малых ожиданиях."""
    observed = [15, 2, 1, 20]
    expected = [12.0, 1.0, 0.4, 18.0]

    merged = merge_rare_intervals(observed,
                                  expected,
                                  min_expected=5.0,
                                  rule=TailMerging.BOTH_TAILS)

    assert merged.merged is True
    assert merged.n_groups < len(observed)
    assert sum(merged.observed) == sum(observed)


@pytest.mark.parametrize("alpha", [0.0, 1.0, -0.1, 1.5])
def test_alpha_outside_unit_interval_is_rejected(alpha: float) -> None:
    """α вне (0, 1) — ошибка валидации pydantic."""
    with pytest.raises(ValidationError):
        CriteriaSettings(criteria=[CriterionId.PEARSON], alpha=alpha)


def test_empty_criteria_rejected() -> None:
    """Пустой перечень критериев отклоняется."""
    with pytest.raises(ValidationError):
        CriteriaSettings(criteria=[], alpha=0.05)


def test_min_expected_must_be_positive() -> None:
    """min_expected >= 1."""
    with pytest.raises(ValidationError):
        CriteriaSettings(criteria=[CriterionId.PEARSON], min_expected=0)


def test_single_value_sample_is_supported(
        make_state: Callable[..., SessionState]) -> None:
    """n=1 не ломает S2."""
    state = make_state([2.5])

    result = run_s2(state, S2Params())

    assert result.status is StageStatus.DONE
    assert state.variation is not None
    assert state.variation.n == 1
