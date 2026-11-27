"""S4: автоотбор кандидатов и ручной override."""

from __future__ import annotations

from typing import Callable

import numpy as np

from core.domain.session import SessionState
from core.distributions.heuristics import score_candidate, suggest_candidates
from core.enums import DistributionId, StageStatus
from core.pipeline.stages.s2_variation_series import S2Params
from core.pipeline.stages.s2_variation_series import run as run_s2
from core.pipeline.stages.s4_hypothesis import S4Params
from core.pipeline.stages.s4_hypothesis import run as run_s4


def _prepared(make_state: Callable[..., SessionState],
              values: np.ndarray,
              *,
              discrete: bool = False) -> SessionState:
    state = make_state(values, discrete=discrete)
    run_s2(state, S2Params())
    return state


def test_normal_data_includes_normal(
        make_state: Callable[..., SessionState],
        sample_normal: Callable[..., np.ndarray]) -> None:
    """На нормальной выборке нормальный закон попадает в кандидаты."""
    state = _prepared(make_state, sample_normal(150))

    candidates = suggest_candidates(state)
    included = {item.distribution for item in candidates if item.included}

    assert DistributionId.NORMAL in included


def test_poisson_data_includes_poisson(
        make_state: Callable[..., SessionState],
        sample_poisson: Callable[..., np.ndarray]) -> None:
    """На пуассоновской выборке закон Пуассона попадает в кандидаты."""
    state = _prepared(make_state, sample_poisson(180), discrete=True)

    candidates = suggest_candidates(state)
    included = {item.distribution for item in candidates if item.included}

    assert DistributionId.POISSON in included


def test_mean_equals_variance_boosts_poisson(
        make_state: Callable[..., SessionState]) -> None:
    """При var ≈ mean балл Пуассона максимален среди дискретных кандидатов."""
    rng = np.random.default_rng(3)
    values = rng.poisson(4.0, 300).astype(float)
    state = _prepared(make_state, values, discrete=True)

    poisson_score = score_candidate(DistributionId.POISSON, state)
    binomial_score = score_candidate(DistributionId.BINOMIAL, state)

    assert poisson_score > binomial_score


def test_non_integer_data_excludes_discrete_laws(
        make_state: Callable[..., SessionState],
        sample_normal: Callable[..., np.ndarray]) -> None:
    """Дробные наблюдения исключают дискретные законы по носителю."""
    state = _prepared(make_state, sample_normal(120))

    candidates = suggest_candidates(state)
    included = {item.distribution for item in candidates if item.included}

    assert DistributionId.POISSON not in included
    assert DistributionId.BINOMIAL not in included


def test_manual_override_selects_requested_families(
        make_state: Callable[..., SessionState],
        sample_normal: Callable[..., np.ndarray]) -> None:
    """Ручной список families переопределяет автоотбор."""
    state = _prepared(make_state, sample_normal(120))

    result = run_s4(
        state,
        S4Params(families=[DistributionId.GAMMA, DistributionId.NORMAL]))

    assert result.status is StageStatus.DONE
    assert state.hypothesis is not None
    assert set(state.hypothesis.selected) == {
        DistributionId.GAMMA, DistributionId.NORMAL
    }
    assert state.hypothesis.mode == "manual"


def test_fisher_has_warning(make_state: Callable[..., SessionState],
                            sample_normal: Callable[..., np.ndarray]) -> None:
    """Закон Фишера всегда сопровождается предупреждением."""
    state = _prepared(make_state, sample_normal(120))

    candidates = suggest_candidates(state)
    fisher = next(item for item in candidates
                  if item.distribution is DistributionId.FISHER)

    assert any("fisher" in warning for warning in fisher.warnings)
