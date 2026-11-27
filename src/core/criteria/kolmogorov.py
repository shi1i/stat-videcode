"""Критерий Колмогорова: ``scipy.stats.kstest`` против ``dist.cdf`` закона."""

from __future__ import annotations

import logging

import numpy as np
from scipy import stats

from core.domain.criteria import CriteriaResult, CriteriaSettings
from core.domain.dataset import Dataset
from core.domain.distributions import DistributionFamily, ParameterEstimates
from core.distributions.families import scipy_dist
from core.enums import CriterionId, Decision, DistributionId

logger = logging.getLogger(__name__)

_MIN_N_KS = 5
_LILLIEFORS_FAMILIES: frozenset[DistributionId] = frozenset(
    {DistributionId.NORMAL, DistributionId.EXPONENTIAL})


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
    """Строит неприменимый результат критерия Колмогорова.

    Args:
        alpha: уровень значимости.
        reason: код причины неприменимости.
        warning: дополнительное предупреждение.

    Returns:
        CriteriaResult: результат с ``applicable=False`` и ``decision=NOT_APPLICABLE``.
    """
    return CriteriaResult(
        criterion=CriterionId.KOLMOGOROV,
        applicable=False,
        decision=Decision.NOT_APPLICABLE,
        alpha=alpha,
        reason=reason,
        warnings=[warning] if warning else [],
    )


def run_kolmogorov(
    dataset: Dataset | None,
    family: DistributionFamily,
    params: ParameterEstimates,
    settings: CriteriaSettings,
) -> CriteriaResult:
    """Применяет критерий Колмогорова к выборке и теоретической CDF закона.

    Args:
        dataset: наблюдения (S1); для дискретных законов не используется.
        family: описание семейства.
        params: оценки параметров закона.
        settings: настройки критериев (α).

    Returns:
        CriteriaResult: статистика KS, p-value и решение; для дискретных законов —
        ``applicable=False`` с причиной ``ks_discrete_not_applicable``.
    """
    alpha = settings.alpha
    if family.is_discrete:
        return _not_applicable(
            alpha,
            "ks_discrete_not_applicable",
            _warn("ks_discrete_not_applicable",
                  "классический критерий KS неприменим к дискретным законам"),
        )
    if dataset is None or not dataset.values:
        return _not_applicable(alpha, "no_data")
    data = np.asarray(dataset.values, dtype=float)
    if data.size < _MIN_N_KS:
        return _not_applicable(
            alpha,
            "sample_too_small",
            _warn(
                "sample_too_small",
                f"для KS нужно не менее {_MIN_N_KS} наблюдений (n={data.size})"
            ),
        )

    warnings_list: list[str] = []
    if params.n_estimated > 0:
        warnings_list.append(
            _warn(
                "ks_pvalue_biased_estimated_params",
                f"параметры оценены по выборке (m={params.n_estimated}): p-value KS смещён",
            ))
    if family.id in _LILLIEFORS_FAMILIES:
        warnings_list.append(
            _warn("ks_lilliefors_not_applied",
                  "поправка Лиллиефорса не применена"))

    dist = scipy_dist(family.id)
    result = stats.kstest(data, dist.cdf, args=params.scipy_args)
    statistic = float(result.statistic)
    p_value = float(result.pvalue)
    decision = Decision.ACCEPT if p_value > alpha else Decision.REJECT

    logger.debug("KS %s: D=%.4f, p=%.4f (α=%.3f) → %s", family.id, statistic,
                 p_value, alpha, decision.value)
    return CriteriaResult(
        criterion=CriterionId.KOLMOGOROV,
        statistic=statistic,
        p_value=p_value,
        dof=None,
        decision=decision,
        applicable=True,
        alpha=alpha,
        warnings=warnings_list,
    )


__all__ = ["run_kolmogorov"]

# TODO(contract): минимальный объём выборки для KS задан в Config.computation.ks_min_n,
# но run_kolmogorov получает только CriteriaSettings — используется константа _MIN_N_KS.
# TODO(contract): флаг Config.computation.ks_lilliefors здесь недоступен, поэтому
# поправка Лиллиефорса не применяется, а выдаётся предупреждение.
