"""Регистрация двенадцати стадий при импорте пакета."""

from __future__ import annotations

import logging
from types import ModuleType

from pydantic import BaseModel

from core.enums import StageId
from core.pipeline import registry
from core.pipeline.stage import StageSpec
from core.pipeline.stages import (
    s0_config,
    s1_data_input,
    s10_comparison,
    s11_report,
    s2_variation_series,
    s3_edf_histogram,
    s4_hypothesis,
    s5_parameter_estimation,
    s6_theoretical_cdf,
    s7_theoretical_probs,
    s8_theoretical_freqs,
    s9_goodness_of_fit,
)

logger = logging.getLogger(__name__)

_MODULES: tuple[ModuleType, ...] = (
    s0_config,
    s1_data_input,
    s2_variation_series,
    s3_edf_histogram,
    s4_hypothesis,
    s5_parameter_estimation,
    s6_theoretical_cdf,
    s7_theoretical_probs,
    s8_theoretical_freqs,
    s9_goodness_of_fit,
    s10_comparison,
    s11_report,
)


def collect_specs() -> dict[StageId, StageSpec]:
    """Собирает спецификации всех стадий из модулей ``sN_*.py``.

    Returns:
        dict[StageId, StageSpec]: спецификации в порядке модулей ``S0``…``S11``.
    """
    specs: dict[StageId, StageSpec] = {}
    for module in _MODULES:
        spec = getattr(module, "SPEC", None)
        if not isinstance(spec, StageSpec):
            raise RuntimeError(
                f"модуль {module.__name__!r} не экспортирует StageSpec SPEC")
        specs[spec.stage_id] = spec
    return specs


#: Модели пользовательских параметров по стадиям.
PARAMS_MODELS: dict[StageId, type[BaseModel]] = {
    spec.stage_id: spec.params_model
    for spec in collect_specs().values()
}


def _register_all() -> None:
    """Регистрирует все стадии в ``STAGE_SPECS``/``STAGES`` (идемпотентно)."""
    for spec in collect_specs().values():
        if spec.stage_id in registry.STAGE_SPECS:
            logger.debug("стадия %s уже зарегистрирована, пропуск",
                         spec.stage_id)
            continue
        registry.register(spec)


_register_all()

logger.debug("зарегистрировано стадий: %d", len(registry.STAGE_SPECS))

__all__ = ["PARAMS_MODELS", "collect_specs"]
