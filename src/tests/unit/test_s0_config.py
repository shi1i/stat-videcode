"""S0: валидация конфигурации, флаги auto/CP, round-trip JSON."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from core.domain.config import AutomationConfig, ComputationConfig, Config, ControlPointConfig
from core.enums import BinningRule, StageId


def test_config_defaults_are_valid() -> None:
    """Config() создаётся с валидными значениями по умолчанию."""
    config = Config()

    assert config.seed == 42
    assert config.yastremsky_theta == 0.5
    assert config.computation.alpha == 0.05
    assert config.computation.binomial_n is None


def test_automation_is_auto_respects_per_stage_override() -> None:
    """per_stage переопределяет глобальный флаг автоматизации."""
    automation = AutomationConfig(enabled=True, per_stage={StageId.S4: False})

    assert automation.is_auto(StageId.S0) is True
    assert automation.is_auto(StageId.S4) is False


def test_control_point_is_required_skips_stages_without_cp() -> None:
    """Стадии без CP не требуют остановки; required_stages включает CP точечно."""
    policy = ControlPointConfig(required=False, required_stages=[StageId.S3])

    assert policy.is_required(StageId.S1) is False
    assert policy.is_required(StageId.S3) is True
    assert policy.is_required(StageId.S2) is False


def test_computation_manual_binning_without_edges_fails() -> None:
    """manual без manual_bin_edges — ошибка валидации."""
    with pytest.raises(ValidationError):
        ComputationConfig(binning_rule=BinningRule.MANUAL)


def test_computation_manual_binning_with_unsorted_edges_fails() -> None:
    """Неубывающие manual_bin_edges отклоняются."""
    with pytest.raises(ValidationError):
        ComputationConfig(
            binning_rule=BinningRule.MANUAL,
            manual_bin_edges=[0.0, 2.0, 1.0],
        )


def test_config_json_round_trip_preserves_values() -> None:
    """to_json/from_json сохраняют все поля конфигурации."""
    config = Config(seed=7,
                    yastremsky_theta=0.7,
                    automation=AutomationConfig(enabled=True))

    restored = Config.from_json(config.to_json())

    assert restored.model_dump() == config.model_dump()
    assert restored.automation.enabled is True


def test_config_rejects_unknown_field() -> None:
    """extra=forbid ловит опечатки во входных данных CP1."""
    with pytest.raises(ValidationError):
        Config.model_validate({"unknown_field": 1})
