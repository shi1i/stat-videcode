"""Критерий Ястремского — арифметическая обёртка над готовой χ²-статистикой."""

from __future__ import annotations

import logging
import math

from core.domain.criteria import CriteriaResult, CriteriaSettings
from core.enums import CriterionId, Decision

logger = logging.getLogger(__name__)

_THRESHOLD = 3.0


def _warn(code: str, message: str) -> str:
    """Формирует предупреждение в формате ``"<код>: <текст>"``.

    Args:
        code: машиночитаемый код предупреждения.
        message: человекочитаемое пояснение.

    Returns:
        str: строка предупреждения.
    """
    return f"{code}: {message}"


def run_yastremsky(
    chi2: float,
    dof: int,
    theta: float,
    settings: CriteriaSettings,
) -> CriteriaResult:
    """Считает критерий Ястремского по готовой χ²-статистике.

    Формула: ``I = (χ² − k) / sqrt(2k + 4θ)``. Гипотеза не отвергается при ``I < 3``.

    Args:
        chi2: статистика χ² (результат ``scipy.stats.chisquare``).
        dof: число степеней свободы ``k`` из того же результата.
        theta: параметр θ (``Config.yastremsky_theta``/``CriteriaSettings.yastremsky_theta``).
        settings: настройки критериев (α для совместимости с другими критериями).

    Returns:
        CriteriaResult: ``statistic = I``; ``p_value`` отсутствует.
    """
    alpha = settings.alpha
    warnings_list: list[str] = []
    k = int(dof)
    if k <= 0:
        return CriteriaResult(
            criterion=CriterionId.YASTREMSKY,
            applicable=False,
            decision=Decision.NOT_APPLICABLE,
            alpha=alpha,
            reason="insufficient_dof",
            warnings=[_warn("insufficient_dof", f"k = {k} <= 0")],
        )

    theta_value = float(theta)
    if theta_value <= 0.0:
        theta_value = float(settings.yastremsky_theta)
        warnings_list.append(
            _warn("theta_fallback",
                  f"θ <= 0, принято значение из настроек: {theta_value:g}"))

    value = (float(chi2) - k) / math.sqrt(2.0 * k + 4.0 * theta_value)
    decision = Decision.ACCEPT if value < _THRESHOLD else Decision.REJECT
    logger.debug(
        "Ястремский: χ²=%.4f, k=%d, θ=%.3f, I=%.4f → %s",
        chi2,
        k,
        theta_value,
        value,
        decision.value,
    )

    # TODO(contract): CriteriaResult.statistic объявлен с ge=0, а I знакопеременна,
    # поэтому результат собирается через model_construct (валидация отключена).
    return CriteriaResult.model_construct(
        criterion=CriterionId.YASTREMSKY,
        distribution=None,
        statistic=value,
        p_value=None,
        dof=k,
        decision=decision,
        applicable=True,
        alpha=alpha,
        reason=None,
        warnings=[
            *warnings_list,
            _warn("yastremsky_threshold",
                  f"I < {_THRESHOLD:g}: гипотеза не отвергается"),
            _warn("yastremsky_theta", f"использовано θ = {theta_value:g}"),
        ],
    )


__all__ = ["run_yastremsky"]
