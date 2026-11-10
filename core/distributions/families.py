"""Фиксированный перечень восьми законов распределения (реестр ``FAMILIES``).

Модуль — тонкая обёртка над ``scipy.stats``: ручных формул плотности/CDF нет.
``DistributionFamily`` берётся из доменного слоя как есть; привязка к scipy-объекту
выполняется здесь через ``scipy_name``.
"""

from __future__ import annotations

import logging
from typing import Iterable

from scipy import stats
from scipy.stats import rv_continuous, rv_discrete

from core.domain.distributions import DistributionFamily
from core.enums import DistributionId, DistributionKind

logger = logging.getLogger(__name__)

ScipyDistribution = rv_continuous | rv_discrete


def _warn(code: str, message: str) -> str:
    """Формирует предупреждение в формате ``"<код>: <текст>"``.

    Args:
        code: машиночитаемый код предупреждения.
        message: человекочитаемое пояснение.

    Returns:
        str: строка предупреждения.
    """
    return f"{code}: {message}"


_WARNING_FISHER = _warn(
    "fisher_not_typical_model",
    "закон Фишера описывает отношение дисперсий, а не типовую модель сырых наблюдений",
)
_WARNING_CHI2 = _warn(
    "chi2_instability_small_sample",
    "χ²(k) — частный случай Gamma(k/2, 2); при малых выборках оценки параметров неустойчивы",
)
_WARNING_BINOMIAL = _warn(
    "binom_n_required",
    "для биномиального закона требуется n (config.computation.binomial_n или int(max(values)))",
)

FAMILIES: dict[DistributionId, DistributionFamily] = {
    DistributionId.POISSON:
    DistributionFamily(
        id=DistributionId.POISSON,
        name="Закон Пуассона",
        scipy_name="poisson",
        kind=DistributionKind.DISCRETE,
        param_names=("mu", "loc"),
        support=(0.0, None),
        fit_kwargs={},
        warnings=[],
    ),
    DistributionId.BINOMIAL:
    DistributionFamily(
        id=DistributionId.BINOMIAL,
        name="Биномиальный закон",
        scipy_name="binom",
        kind=DistributionKind.DISCRETE,
        param_names=("n", "p", "loc"),
        support=(0.0, None),
        fit_kwargs={},  # bounds={'n': (n, n)} добавляет fitting.py
        warnings=[_WARNING_BINOMIAL],
    ),
    DistributionId.NORMAL:
    DistributionFamily(
        id=DistributionId.NORMAL,
        name="Нормальный закон",
        scipy_name="norm",
        kind=DistributionKind.CONTINUOUS,
        param_names=("loc", "scale"),
        support=(None, None),
        fit_kwargs={},
        warnings=[],
    ),
    DistributionId.EXPONENTIAL:
    DistributionFamily(
        id=DistributionId.EXPONENTIAL,
        name="Экспоненциальный (показательный) закон",
        scipy_name="expon",
        kind=DistributionKind.CONTINUOUS,
        param_names=("loc", "scale"),
        support=(0.0, None),
        fit_kwargs={"floc": 0.0},
        warnings=[],
    ),
    DistributionId.MAXWELL:
    DistributionFamily(
        id=DistributionId.MAXWELL,
        name="Закон Максвелла",
        scipy_name="maxwell",
        kind=DistributionKind.CONTINUOUS,
        param_names=("loc", "scale"),
        support=(0.0, None),
        fit_kwargs={"floc": 0.0},
        warnings=[],
    ),
    DistributionId.FISHER:
    DistributionFamily(
        id=DistributionId.FISHER,
        name="Закон Фишера (F)",
        scipy_name="f",
        kind=DistributionKind.CONTINUOUS,
        param_names=("dfn", "dfd", "loc", "scale"),
        support=(0.0, None),
        fit_kwargs={"floc": 0.0},
        warnings=[_WARNING_FISHER],
    ),
    DistributionId.CHI2:
    DistributionFamily(
        id=DistributionId.CHI2,
        name="Распределение χ²",
        scipy_name="chi2",
        kind=DistributionKind.CONTINUOUS,
        param_names=("df", "loc", "scale"),
        support=(0.0, None),
        fit_kwargs={"floc": 0.0},
        warnings=[_WARNING_CHI2],
    ),
    DistributionId.GAMMA:
    DistributionFamily(
        id=DistributionId.GAMMA,
        name="Гамма-распределение",
        scipy_name="gamma",
        kind=DistributionKind.CONTINUOUS,
        param_names=("a", "loc", "scale"),
        support=(0.0, None),
        fit_kwargs={"floc": 0.0},
        warnings=[],
    ),
}


def get_family(dist_id: DistributionId) -> DistributionFamily:
    """Возвращает описание семейства по идентификатору закона.

    Args:
        dist_id: идентификатор закона из фиксированного перечня.

    Returns:
        DistributionFamily: описание семейства.

    Raises:
        KeyError: если закон отсутствует в реестре (нарушение инварианта пакета).
    """
    try:
        return FAMILIES[dist_id]
    except KeyError as exc:  # pragma: no cover - защита от рассинхронизации enum/реестра
        raise KeyError(
            f"семейство {dist_id!r} отсутствует в FAMILIES") from exc


def scipy_dist(dist_id: DistributionId) -> ScipyDistribution:
    """Резолвит scipy-объект распределения по ``DistributionFamily.scipy_name``.

    Args:
        dist_id: идентификатор закона.

    Returns:
        ScipyDistribution: незамороженный объект ``scipy.stats`` (rv_continuous/rv_discrete).

    Raises:
        AttributeError: если ``scipy_name`` семейства отсутствует в ``scipy.stats``.
    """
    family = get_family(dist_id)
    try:
        return getattr(stats, family.scipy_name)
    except AttributeError as exc:
        raise AttributeError(
            f"scipy.stats не содержит распределения {family.scipy_name!r} (закон {dist_id!r})"
        ) from exc


def families_of(kind: DistributionKind) -> list[DistributionFamily]:
    """Возвращает семейства заданного типа (дискретные или непрерывные).

    Args:
        kind: тип закона.

    Returns:
        list[DistributionFamily]: семейства в порядке объявления ``FAMILIES``.
    """
    return [family for family in FAMILIES.values() if family.kind is kind]


def family_warnings(dist_id: DistributionId) -> list[str]:
    """Возвращает статические предупреждения по закону.

    Args:
        dist_id: идентификатор закона.

    Returns:
        list[str]: предупреждения (Fisher, χ²(k), n для биномиального), возможно пустой список.
    """
    return list(get_family(dist_id).warnings)


def _validate_registry(
        families: dict[DistributionId, DistributionFamily]) -> None:
    """Проверяет инварианты реестра при импорте модуля.

    Args:
        families: реестр семейств.

    Raises:
        ValueError: если реестр неполон или ключ не совпадает с ``family.id``.
    """
    if len(families) != len(DistributionId):
        raise ValueError(
            f"FAMILIES должен содержать {len(DistributionId)} законов, а не {len(families)}"
        )
    for key, family in families.items():
        if key is not family.id:
            raise ValueError(
                f"ключ реестра {key!r} не совпадает с family.id {family.id!r}")
        if not hasattr(stats, family.scipy_name):
            raise ValueError(
                f"scipy.stats не содержит распределения {family.scipy_name!r}")


_validate_registry(FAMILIES)

__all__ = [
    "FAMILIES",
    "ScipyDistribution",
    "families_of",
    "family_warnings",
    "get_family",
    "scipy_dist",
]
