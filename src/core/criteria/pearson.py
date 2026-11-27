"""Критерий Пирсона: ``scipy.stats.chisquare`` без ручных формул статистики."""

from __future__ import annotations

import logging

import numpy as np
from scipy import stats

from core.domain.criteria import CriteriaResult, CriteriaSettings
from core.domain.distributions import TheoreticalFreqs
from core.enums import CriterionId, Decision

logger = logging.getLogger(__name__)


def _warn(code: str, message: str) -> str:
    """Формирует предупреждение в формате ``"<код>: <текст>"``.

    Args:
        code: машиночитаемый код предупреждения.
        message: человекочитаемое пояснение.

    Returns:
        str: строка предупреждения.
    """
    return f"{code}: {message}"


def _not_applicable(alpha: float,
                    reason: str,
                    warning: str | None = None) -> CriteriaResult:
    """Строит неприменимый результат критерия Пирсона.

    Args:
        alpha: уровень значимости.
        reason: код причины неприменимости.
        warning: дополнительное предупреждение.

    Returns:
        CriteriaResult: результат с ``applicable=False`` и ``decision=NOT_APPLICABLE``.
    """
    return CriteriaResult(
        criterion=CriterionId.PEARSON,
        applicable=False,
        decision=Decision.NOT_APPLICABLE,
        alpha=alpha,
        reason=reason,
        warnings=[warning] if warning else [],
    )


def run_pearson(
    freqs: TheoreticalFreqs,
    settings: CriteriaSettings,
    *,
    n_params: int = 0,
) -> CriteriaResult:
    """Применяет критерий Пирсона к наблюдаемым и ожидаемым частотам.

    Args:
        freqs: частоты после объединения редких интервалов (S8).
        settings: настройки критериев (α).
        n_params: число оценённых параметров закона (``ddof`` в ``chisquare``);
            берётся из ``ParameterEstimates.n_estimated`` вызывающей стадией.

    Returns:
        CriteriaResult: статистика χ², p-value, число степеней свободы и решение.
    """
    alpha = settings.alpha
    observed = np.asarray(freqs.observed, dtype=float)
    expected = np.asarray(freqs.expected, dtype=float)
    warnings_list: list[str] = []

    if observed.size < 2:
        return _not_applicable(alpha, "insufficient_bins")
    if expected.size != observed.size:
        return _not_applicable(alpha, "freq_shape_mismatch")
    if np.any(expected <= 0.0):
        return _not_applicable(alpha, "expected_zero",
                               _warn("expected_zero", "частота n·p <= 0"))

    total_observed = float(observed.sum())
    total_expected = float(expected.sum())
    if total_observed <= 0.0 or total_expected <= 0.0:
        return _not_applicable(alpha, "empty_sample")

    tolerance = 1e-9 * max(1.0, total_observed)
    if abs(total_expected - total_observed) > tolerance:
        expected = expected * (total_observed / total_expected)
        warnings_list.append(
            _warn(
                "expected_rescaled",
                f"ожидаемые частоты масштабированы к сумме наблюдаемых ({total_expected:.6g} → {total_observed:.6g})",
            ))

    ddof = int(max(n_params, 0))
    dof = int(observed.size) - 1 - ddof
    if dof < 1:
        return CriteriaResult(
            criterion=CriterionId.PEARSON,
            applicable=False,
            decision=Decision.NOT_APPLICABLE,
            alpha=alpha,
            reason="insufficient_dof",
            warnings=[
                *warnings_list,
                _warn("insufficient_dof", f"k - 1 - m = {dof} <= 0")
            ],
        )

    result = stats.chisquare(f_obs=observed, f_exp=expected, ddof=ddof)
    statistic = float(result.statistic)
    p_value = float(result.pvalue)
    decision = Decision.ACCEPT if p_value > alpha else Decision.REJECT

    logger.debug(
        "Пирсон: χ²=%.4f, dof=%d, p=%.4f (α=%.3f) → %s",
        statistic,
        dof,
        p_value,
        alpha,
        decision.value,
    )
    return CriteriaResult(
        criterion=CriterionId.PEARSON,
        statistic=statistic,
        p_value=p_value,
        dof=dof,
        decision=decision,
        applicable=True,
        alpha=alpha,
        warnings=warnings_list,
    )


__all__ = ["run_pearson"]

# TODO(contract): число оценённых параметров m отсутствует в CriteriaSettings/TheoreticalFreqs,
# поэтому передаётся keyword-параметром n_params (значение по умолчанию 0 сохраняет
# исходную сигнатуру §2.26).
