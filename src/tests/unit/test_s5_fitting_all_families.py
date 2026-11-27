"""S5: подгонка параметров всех восьми законов через scipy.stats.fit."""

from __future__ import annotations

from typing import Callable

import numpy as np
import pytest
from scipy import stats

from core.distributions.families import get_family
from core.distributions.fitting import fit_all, fit_family
from core.domain.config import Config
from core.enums import DistributionId


@pytest.fixture
def config() -> Config:
    """Конфигурация с фиксированным seed.

    Returns:
        Config: конфигурация для подгонки.
    """
    return Config(seed=42)


def test_normal_recovers_moments(sample_normal: Callable[..., np.ndarray],
                                 config: Config) -> None:
    """Нормальный закон восстанавливает loc≈0, scale≈1."""
    estimates = fit_family(get_family(DistributionId.NORMAL),
                           sample_normal(250, 1),
                           config=config)

    assert estimates.success is True
    assert estimates.params["loc"] == pytest.approx(0.0, abs=0.25)
    assert estimates.params["scale"] == pytest.approx(1.0, abs=0.25)
    assert estimates.n_estimated == 2


def test_exponential_scale_is_inverse_rate(
        sample_exponential: Callable[..., np.ndarray], config: Config) -> None:
    """Для показательного с floc=0 scale ≈ 1/λ."""
    estimates = fit_family(get_family(DistributionId.EXPONENTIAL),
                           sample_exponential(250, 2),
                           config=config)

    assert estimates.fixed["loc"] == 0.0
    assert estimates.params["scale"] == pytest.approx(1.0 / 1.5, rel=0.25)


def test_poisson_recovers_lambda(sample_poisson: Callable[..., np.ndarray],
                                 config: Config) -> None:
    """Для Пуассона mu ≈ λ."""
    estimates = fit_family(get_family(DistributionId.POISSON),
                           sample_poisson(300, 3),
                           config=config)

    assert estimates.params["mu"] == pytest.approx(3.0, abs=0.4)


def test_gamma_recovers_shape(sample_gamma: Callable[..., np.ndarray],
                              config: Config) -> None:
    """Гамма-распределение восстанавливает форму и масштаб."""
    estimates = fit_family(get_family(DistributionId.GAMMA),
                           sample_gamma(250, 4),
                           config=config)

    assert estimates.params["a"] == pytest.approx(2.0, rel=0.4)
    assert estimates.params["scale"] == pytest.approx(0.5, rel=0.4)


def test_binomial_infers_n_with_warning(sample_binomial: Callable[...,
                                                                  np.ndarray],
                                        config: Config) -> None:
    """n выводится из max(values) и сопровождается предупреждением."""
    values = sample_binomial(220, 5)

    estimates = fit_family(get_family(DistributionId.BINOMIAL),
                           values,
                           config=config)

    assert estimates.fixed["n"] >= float(np.max(values))
    assert any("binom_n_inferred" in warning for warning in estimates.warnings)
    assert estimates.params["p"] == pytest.approx(0.4, abs=0.12)


def test_binomial_respects_config_n(
        sample_binomial: Callable[..., np.ndarray]) -> None:
    """Явное n из конфигурации имеет приоритет и снимает предупреждение."""
    config = Config.model_validate({
        "computation": {
            "binomial_n": 10
        },
        "yastremsky_theta": 0.5
    })

    estimates = fit_family(get_family(DistributionId.BINOMIAL),
                           sample_binomial(150, 6),
                           config=config)

    assert estimates.fixed["n"] == 10.0
    assert not any("binom_n_inferred" in warning
                   for warning in estimates.warnings)


def test_maxwell_fits_successfully(config: Config) -> None:
    """Закон Максвелла подгоняется без ошибок.

    Выборка генерируется через ``scipy.stats.maxwell.rvs``: в
    ``numpy.random.Generator`` метода ``maxwell`` нет (§7 CONTRACT.md).
    """
    values = stats.maxwell.rvs(loc=0.0, scale=1.0, size=200, random_state=8)

    estimates = fit_family(get_family(DistributionId.MAXWELL),
                           values,
                           config=config)

    assert estimates.success is True
    assert estimates.fixed["loc"] == 0.0
    assert estimates.params["scale"] == pytest.approx(1.0, rel=0.3)


def test_fisher_and_chi2_carry_warnings(config: Config) -> None:
    """Фишер и χ²(k) всегда несут статические предупреждения."""
    values = np.random.default_rng(9).chisquare(4.0, 150)

    fisher = fit_family(get_family(DistributionId.FISHER),
                        values,
                        config=config)
    chi2 = fit_family(get_family(DistributionId.CHI2), values, config=config)

    assert any("fisher_not_typical_model" in warning
               for warning in fisher.warnings)
    assert any("chi2_instability_small_sample" in warning
               for warning in chi2.warnings)
    assert chi2.params["df"] == pytest.approx(4.0, rel=0.5)


def test_fit_all_covers_requested_families(sample_normal: Callable[...,
                                                                   np.ndarray],
                                           config: Config) -> None:
    """fit_all возвращает оценку для каждого запрошенного закона."""
    families = [
        get_family(dist)
        for dist in (DistributionId.NORMAL, DistributionId.GAMMA)
    ]

    estimates = fit_all(families, sample_normal(150, 10), config=config)

    assert set(estimates) == {DistributionId.NORMAL, DistributionId.GAMMA}
    assert all(item.success for item in estimates.values())


def test_fit_all_reports_failure_without_raising(config: Config) -> None:
    """Неудачная подгонка не поднимает исключение, а помечается success=False."""
    values = np.full(30, 5.0)

    estimates = fit_all([get_family(DistributionId.FISHER)],
                        values,
                        config=config)

    assert DistributionId.FISHER in estimates
