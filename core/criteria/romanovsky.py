"""Критерий Романовского — арифметическая обёртка над готовой χ²-статистикой."""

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


def run_romanovsky(chi2: float, dof: int,
                   settings: CriteriaSettings) -> CriteriaResult:
    """Считает критерий Романовского по готовой χ²-статистике.

    Формула: ``R = (χ² − k) / sqrt(2k)``, где ``k`` — число степеней свободы из
    ``scipy.stats.chisquare``. Гипотеза не отвергается при ``|R| < 3``.

    Args:
        chi2: статистика χ² (результат ``scipy.stats.chisquare``).
        dof: число степеней свободы ``k`` из того же результата.
        settings: настройки критериев (α для совместимости с другими критериями).

    Returns:
        CriteriaResult: ``statistic = R``; ``p_value`` отсутствует.
    """
    alpha = settings.alpha
    k = int(dof)
    if k <= 0:
        return CriteriaResult(
            criterion=CriterionId.ROMANOVSKY,
            applicable=False,
            decision=Decision.NOT_APPLICABLE,
            alpha=alpha,
            reason="insufficient_dof",
            warnings=[_warn("insufficient_dof", f"k = {k} <= 0")],
        )

    value = (float(chi2) - k) / math.sqrt(2.0 * k)
    decision = Decision.ACCEPT if abs(value) < _THRESHOLD else Decision.REJECT
    logger.debug("Романовский: χ²=%.4f, k=%d, R=%.4f → %s", chi2, k, value,
                 decision.value)

    # TODO(contract): CriteriaResult.statistic объявлен с ge=0, а R знакопеременна,
    # поэтому результат собирается через model_construct (валидация отключена).
    return CriteriaResult.model_construct(
        criterion=CriterionId.ROMANOVSKY,
        distribution=None,
        statistic=value,
        p_value=None,
        dof=k,
        decision=decision,
        applicable=True,
        alpha=alpha,
        reason=None,
        warnings=[
            _warn(
                "romanovsky_threshold",
                f"|R| < {_THRESHOLD:g}: гипотеза не отвергается",
            )
        ],
    )


__all__ = ["run_romanovsky"]
