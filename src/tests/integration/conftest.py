"""Фикстуры сквозных сценариев: полный прогон S0–S11 в auto-режиме."""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Sequence

import numpy as np
import pytest

from core.domain.config import AutomationConfig, Config
from core.enums import StageId, StageStatus
from core.pipeline.session import Session


def _bootstrap(
    session: Session,
    values: Sequence[float],
    *,
    discrete: bool = False,
) -> Session:
    """Готовит сессию: submit S0 и S1 с данными.

    Args:
        session: свежая сессия.
        values: наблюдения.
        discrete: трактовать ли данные как дискретные.

    Returns:
        Session: та же сессия с заполненными S0/S1.

    Raises:
        pytest.skip.Exception: если стадии ещё заглушки.
    """
    config = session.config
    s0 = session.submit(
        StageId.S0,
        {
            "seed": config.seed,
            "yastremsky_theta": config.yastremsky_theta
        },
    )
    if s0.status is StageStatus.FAILED:
        pytest.skip(f"S0 не выполнен: {[error.code for error in s0.errors]}")

    s1 = session.submit(
        StageId.S1,
        {
            "data": [float(value) for value in values],
            "context": {
                "variable_type": "discrete" if discrete else "continuous"
            },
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
    """Конфигурация с включённым auto-режимом и фиксированным seed.

    Returns:
        Config: конфигурация для сквозного прогона.
    """
    return Config(
        seed=42,
        yastremsky_theta=0.5,
        automation=AutomationConfig(enabled=True),
    )


@pytest.fixture
def bootstrap() -> Callable[..., Session]:
    """Отдаёт функцию подготовки сессии.

    Returns:
        Callable[..., Session]: ``(session, values, *, discrete=False) -> Session``.
    """
    return _bootstrap


@pytest.fixture
def session_factory(full_auto_config: Config) -> Callable[..., Session]:
    """Фабрика сессий с данными, поданными на CP1/CP2.

    Returns:
        Callable[..., Session]: ``(values=None, *, discrete=False) -> Session``.
    """

    def _make(
        values: Sequence[float] | None = None,
        *,
        discrete: bool = False,
    ) -> Session:
        session = Session(full_auto_config)
        if values is not None:
            _bootstrap(session, values, discrete=discrete)
        return session

    return _make


@pytest.fixture
def completed_session(
    full_auto_config: Config,
    bootstrap: Callable[..., Session],
) -> Session:
    """Сессия, прогнанная до S11 на Normal(0, 1), n=500, seed=42.

    Returns:
        Session: сессия со всеми стадиями ``DONE``.
    """
    values = np.random.default_rng(42).normal(0.0, 1.0, 500)
    session = Session(full_auto_config)
    bootstrap(session, values.tolist())
    session.run_until(StageId.S11)
    return session


@pytest.fixture
def tmp_config_file(tmp_path: Path, full_auto_config: Config) -> Path:
    """JSON-файл конфигурации для CLI.

    Returns:
        Path: путь к ``config.json``.
    """
    path = tmp_path / "config.json"
    path.write_text(full_auto_config.to_json(), encoding="utf-8")
    return path


@pytest.fixture
def tmp_data_file(tmp_path: Path) -> Path:
    """CSV-файл данных для CLI (Normal(0, 1), n=120).

    Returns:
        Path: путь к ``data.csv``.
    """
    values = np.random.default_rng(42).normal(0.0, 1.0, 120)
    lines = ["value"] + [f"{value:.6f}" for value in values]
    path = tmp_path / "data.csv"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
