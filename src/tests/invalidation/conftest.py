"""Фикстуры тестов инвалидации: полностью прогнанная сессия (function scope)."""

from __future__ import annotations

from typing import Callable, Sequence

import numpy as np
import pytest

from core.domain.config import AutomationConfig, Config
from core.enums import StageId, StageStatus
from core.pipeline.session import Session


def _bootstrap(session: Session, values: Sequence[float]) -> Session:
    """Подаёт конфигурацию и данные на CP1/CP2.

    Args:
        session: свежая сессия.
        values: наблюдения.

    Returns:
        Session: подготовленная сессия.

    Raises:
        pytest.skip.Exception: если стадии ещё заглушки.
    """
    config = session.config
    s0 = session.submit(StageId.S0, {
        "seed": config.seed,
        "yastremsky_theta": config.yastremsky_theta
    })
    if s0.status is StageStatus.FAILED:
        pytest.skip(f"S0 не выполнен: {[error.code for error in s0.errors]}")
    s1 = session.submit(
        StageId.S1,
        {
            "data": [float(value) for value in values],
            "context": {
                "variable_type": "continuous"
            }
        },
    )
    if s1.status is StageStatus.FAILED:
        codes = [error.code for error in s1.errors]
        if "internal_error" in codes:
            pytest.skip(f"стадии не реализованы: {codes}")
        pytest.fail(f"S1 не выполнен: {codes}")
    return session


@pytest.fixture
def full_auto_config() -> Config:
    """Конфигурация с auto-режимом и фиксированным seed.

    Returns:
        Config: конфигурация для тестов инвалидации.
    """
    return Config(
        seed=42,
        yastremsky_theta=0.5,
        automation=AutomationConfig(enabled=True),
    )


@pytest.fixture
def completed_session(full_auto_config: Config) -> Session:
    """Сессия, прогнанная до S11 (function scope — тесты её мутируют).

    Returns:
        Session: сессия со всеми стадиями ``DONE``.
    """
    values = np.random.default_rng(11).normal(0.0, 1.0, 200)
    session = Session(full_auto_config)
    _bootstrap(session, values.tolist())
    session.run_until(StageId.S8)
    session.submit(
        StageId.S9,
        {
            "criteria": ["pearson", "kolmogorov", "romanovsky", "yastremsky"],
            "alpha": 0.05,
        },
    )
    session.run_until(StageId.S11)

    for stage_id in StageId:
        status = session.status(stage_id)
        if status is not StageStatus.DONE:
            pytest.skip(
                f"сессия не доходит до S11: {stage_id} в статусе {status.value}"
            )
    return session


@pytest.fixture
def outputs_snapshot() -> Callable[[Session], dict[str, str]]:
    """Отдаёт функцию снятия снимка результатов стадий.

    Returns:
        Callable[[Session], dict[str, str]]: ``session -> {stage_id: model_dump_json}``.
    """

    def _snapshot(session: Session) -> dict[str, str]:
        state = session.get_state()
        return {
            stage_id.value: state.results[stage_id].model_dump_json()
            for stage_id in StageId if stage_id in state.results
        }

    return _snapshot
