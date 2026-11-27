"""Оркестрация критериев для одного закона (S9): χ² считается один раз."""

from __future__ import annotations

import logging

from core.criteria.kolmogorov import run_kolmogorov
from core.criteria.pearson import run_pearson
from core.criteria.romanovsky import run_romanovsky
from core.criteria.yastremsky import run_yastremsky
from core.domain.criteria import CriteriaResult, CriteriaSettings
from core.domain.session import SessionState
from core.distributions.families import get_family
from core.enums import CriterionId, Decision, DistributionId

logger = logging.getLogger(__name__)

_MIN_N_KS = 5


def _warn(code: str, message: str) -> str:
    """Формирует предупреждение в формате ``"<код>: <текст>"``.

    Args:
        code: машиночитаемый код предупреждения.
        message: человекочитаемое пояснение.

    Returns:
        str: строка предупреждения.
    """
    return f"{code}: {message}"


def _failure(
    criterion: CriterionId,
    dist_id: DistributionId,
    alpha: float,
    reason: str,
    warning: str | None = None,
) -> CriteriaResult:
    """Строит неприменимый результат критерия.

    Args:
        criterion: идентификатор критерия.
        dist_id: проверяемый закон.
        alpha: уровень значимости.
        reason: код причины неприменимости.
        warning: дополнительное предупреждение.

    Returns:
        CriteriaResult: результат с ``applicable=False`` и ``decision=NOT_APPLICABLE``.
    """
    return CriteriaResult(
        criterion=criterion,
        distribution=dist_id,
        applicable=False,
        decision=Decision.NOT_APPLICABLE,
        alpha=alpha,
        reason=reason,
        warnings=[warning] if warning else [],
    )


def applicability(
    state: SessionState,
    dist_id: DistributionId,
    criterion: CriterionId,
) -> tuple[bool, str | None]:
    """Проверяет применимость критерия к закону в текущем состоянии.

    Args:
        state: состояние сессии.
        dist_id: идентификатор закона.
        criterion: идентификатор критерия.

    Returns:
        tuple[bool, str | None]: флаг применимости и код причины (``None`` при ``True``).
    """
    try:
        family = get_family(dist_id)
    except KeyError:
        return False, "unknown_family"

    estimates = state.estimates.get(dist_id)
    if estimates is None or not estimates.success:
        return False, "no_estimates"

    if criterion is CriterionId.KOLMOGOROV:
        if family.is_discrete:
            return False, "ks_discrete_not_applicable"
        if state.dataset is None or len(state.dataset.values) < _MIN_N_KS:
            return False, "sample_too_small"
        return True, None

    freqs = state.freqs.get(dist_id)
    if freqs is None:
        return False, "no_theoretical_freqs"
    if len(freqs.observed) < 2:
        return False, "insufficient_bins"
    return True, None


def _from_chi2(
    criterion: CriterionId,
    base: CriteriaResult | None,
    dist_id: DistributionId,
    settings: CriteriaSettings,
) -> CriteriaResult:
    """Строит Романовского/Ястремского из готовой χ²-статистики.

    Args:
        criterion: идентификатор критерия (ROMANOVSKY или YASTREMSKY).
        base: результат Пирсона (носитель χ²-статистики и ``dof``).
        dist_id: проверяемый закон.
        settings: настройки критериев.

    Returns:
        CriteriaResult: результат обёртки либо неприменимый результат.
    """
    if base is None or not base.applicable or base.statistic is None or base.dof is None:
        return _failure(criterion, dist_id, settings.alpha, "chi2_unavailable")
    if criterion is CriterionId.ROMANOVSKY:
        return run_romanovsky(base.statistic, base.dof, settings)
    return run_yastremsky(base.statistic, base.dof, settings.yastremsky_theta,
                          settings)


def evaluate_family(
    state: SessionState,
    dist_id: DistributionId,
    settings: CriteriaSettings,
) -> list[CriteriaResult]:
    """Применяет все запрошенные критерии к одному закону.

    χ²-статистика считается один раз (``run_pearson``) и переиспользуется
    критериями Романовского и Ястремского.

    Args:
        state: состояние сессии.
        dist_id: идентификатор закона.
        settings: настройки критериев (перечень, α, θ).

    Returns:
        list[CriteriaResult]: результаты в порядке ``settings.criteria``.
    """
    alpha = settings.alpha
    try:
        family = get_family(dist_id)
    except KeyError:
        return [
            _failure(criterion, dist_id, alpha, "unknown_family")
            for criterion in settings.criteria
        ]

    estimates = state.estimates.get(dist_id)
    if estimates is None or not estimates.success:
        return [
            _failure(criterion, dist_id, alpha, "no_estimates",
                     _warn("no_estimates", "параметры не оценены"))
            for criterion in settings.criteria
        ]

    chi2_base: CriteriaResult | None = None
    if any(criterion.uses_chi2 for criterion in settings.criteria):
        freqs = state.freqs.get(dist_id)
        if freqs is None:
            logger.debug(
                "нет ожидаемых частот для %s: χ²-критерии неприменимы",
                dist_id)
        else:
            try:
                chi2_base = run_pearson(freqs,
                                        settings,
                                        n_params=estimates.n_estimated)
            except Exception:  # noqa: BLE001 - одна упавшая стадия не должна ломать S9
                logger.exception("χ² для %s не посчитан", dist_id)
                chi2_base = None

    collected: dict[CriterionId, CriteriaResult] = {}
    for criterion in settings.criteria:
        try:
            if criterion is CriterionId.KOLMOGOROV:
                result = run_kolmogorov(state.dataset, family, estimates,
                                        settings)
            elif criterion is CriterionId.PEARSON:
                result = chi2_base or _failure(criterion, dist_id, alpha,
                                               "chi2_unavailable")
            elif criterion is CriterionId.ROMANOVSKY:
                result = _from_chi2(criterion, chi2_base, dist_id, settings)
            else:
                result = _from_chi2(CriterionId.YASTREMSKY, chi2_base, dist_id,
                                    settings)
        except Exception:  # noqa: BLE001
            logger.exception("критерий %s упал для закона %s", criterion,
                             dist_id)
            result = _failure(criterion, dist_id, alpha, "criterion_error")
        collected[criterion] = result.model_copy(
            update={"distribution": dist_id})

    return [collected[criterion] for criterion in settings.criteria]


__all__ = ["applicability", "evaluate_family"]
