"""Общие фикстуры unit-тестов ядра."""

from __future__ import annotations

from typing import Any, Callable, Sequence

import numpy as np
import pytest

from core.domain.config import AutomationConfig, Config
from core.domain.dataset import DataContext, Dataset
from core.domain.session import SessionState
from core.enums import StageId, StageStatus, VariableType
from core.pipeline.session import Session

N_DEFAULT = 150


@pytest.fixture
def sample_normal() -> Callable[..., np.ndarray]:
    """Фабрика выборок из Normal(0, 1).

    Returns:
        Callable[..., np.ndarray]: функция ``(n=150, seed=42) -> ndarray``.
    """

    def _make(n: int = N_DEFAULT, seed: int = 42) -> np.ndarray:
        return np.random.default_rng(seed).normal(0.0, 1.0, n)

    return _make


@pytest.fixture
def sample_exponential() -> Callable[..., np.ndarray]:
    """Фабрика выборок из Exponential(λ=1.5).

    Returns:
        Callable[..., np.ndarray]: функция ``(n=150, seed=42) -> ndarray``.
    """

    def _make(n: int = N_DEFAULT, seed: int = 42) -> np.ndarray:
        return np.random.default_rng(seed).exponential(1.0 / 1.5, n)

    return _make


@pytest.fixture
def sample_poisson() -> Callable[..., np.ndarray]:
    """Фабрика выборок из Poisson(λ=3).

    Returns:
        Callable[..., np.ndarray]: функция ``(n=150, seed=42) -> ndarray`` (целые значения).
    """

    def _make(n: int = N_DEFAULT, seed: int = 42) -> np.ndarray:
        return np.random.default_rng(seed).poisson(3.0, n).astype(float)

    return _make


@pytest.fixture
def sample_gamma() -> Callable[..., np.ndarray]:
    """Фабрика выборок из Gamma(shape=2, scale=0.5).

    Returns:
        Callable[..., np.ndarray]: функция ``(n=150, seed=42) -> ndarray``.
    """

    def _make(n: int = N_DEFAULT, seed: int = 42) -> np.ndarray:
        return np.random.default_rng(seed).gamma(2.0, 0.5, n)

    return _make


@pytest.fixture
def default_config() -> Config:
    """Базовая конфигурация с auto-режимом и фиксированным seed.

    Returns:
        Config: конфигурация с ``seed=42``, ``yastremsky_theta=0.5``, auto-режимом.
    """
    return Config(
        seed=42,
        yastremsky_theta=0.5,
        automation=AutomationConfig(enabled=True),
    )


@pytest.fixture
def make_state(default_config: Config) -> Callable[..., SessionState]:
    """Фабрика состояний сессии с готовыми данными.

    Returns:
        Callable[..., SessionState]: функция ``(values=None, *, discrete=False, context=None)``.
    """

    def _make(
        values: Sequence[float] | None = None,
        *,
        discrete: bool = False,
        context: DataContext | None = None,
    ) -> SessionState:
        state = SessionState(config=default_config)
        if values is not None:
            state.dataset = Dataset.from_values(list(values))
            state.context = context or DataContext(
                variable_type=VariableType.DISCRETE
                if discrete else VariableType.CONTINUOUS,
                integer_only=True if discrete else None,
            )
        return state

    return _make


@pytest.fixture
def make_session(
        default_config: Config,
        make_state: Callable[..., SessionState]) -> Callable[..., Session]:
    """Фабрика сессий над подготовленным состоянием.

    Returns:
        Callable[..., Session]: функция ``(values=None, *, discrete=False) -> Session``.
    """

    def _make(
        values: Sequence[float] | None = None,
        *,
        discrete: bool = False,
    ) -> Session:
        state = make_state(values, discrete=discrete)
        return Session(config=default_config, state=state)

    return _make


@pytest.fixture(scope="module")
def completed_session() -> Session:
    """Сессия, прогнанная до S11 на Normal(0, 1), n=120, seed=7.

    Returns:
        Session: сессия со статусами S0–S11 ``DONE``.
    """
    config = Config(seed=42,
                    yastremsky_theta=0.5,
                    automation=AutomationConfig(enabled=True))
    data = np.random.default_rng(7).normal(0.0, 1.0, 120).tolist()
    session = Session(config)

    try:
        session.submit(StageId.S0, config.model_dump(mode="json"))
        session.submit(
            StageId.S1,
            {
                "data": data,
                "context": {
                    "variable_type": VariableType.CONTINUOUS.value
                }
            },
        )
        session.run_until(StageId.S3)
        session.submit(StageId.S4,
                       {"families": ["normal", "gamma", "exponential"]})
        session.submit(
            StageId.S5,
            {
                "criteria":
                ["pearson", "kolmogorov", "romanovsky", "yastremsky"],
                "alpha": 0.05,
            },
        )
        session.run_until(StageId.S8)
        session.submit(
            StageId.S9,
            {
                "criteria":
                ["pearson", "kolmogorov", "romanovsky", "yastremsky"],
                "alpha": 0.05,
            },
        )
        session.submit(StageId.S10, {"rule": "max_pvalue"})
        session.submit(StageId.S11, {})
    except NotImplementedError as exc:  # стадии ещё не реализованы
        pytest.skip(f"стадии не реализованы: {exc}")

    assert session.status(StageId.S11) is StageStatus.DONE
    return session


@pytest.fixture
def discrete_session(sample_poisson: Callable[..., np.ndarray]) -> Session:
    """Сессия с дискретными данными Poisson(3), прогнанная до S4.

    Returns:
        Session: сессия с дискретным контекстом и готовым вариационным рядом.
    """
    config = Config(seed=42, automation=AutomationConfig(enabled=True))
    values = sample_poisson(120, 11).tolist()
    session = Session(config)
    session.submit(StageId.S0, config.model_dump(mode="json"))
    session.submit(
        StageId.S1,
        {
            "data": values,
            "context": {
                "variable_type": VariableType.DISCRETE.value
            }
        },
    )
    session.run_until(StageId.S3)
    return session


@pytest.fixture
def sample_binomial() -> Callable[..., np.ndarray]:
    """Фабрика выборок из Binomial(n=10, p=0.4).

    Returns:
        Callable[..., np.ndarray]: функция ``(n=150, seed=42) -> ndarray``.
    """

    def _make(n: int = N_DEFAULT, seed: int = 42) -> np.ndarray:
        return np.random.default_rng(seed).binomial(10, 0.4, n).astype(float)

    return _make


def stage_payload(stage: Any) -> dict[str, Any]:
    """Возвращает JSON-представление ``outputs`` результата стадии.

    Args:
        stage: ``StageResult``.

    Returns:
        dict[str, Any]: ``outputs`` в JSON-нативном виде.
    """
    return {key: value for key, value in stage.outputs.items()}
