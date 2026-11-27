"""Эвристики автоотбора кандидатов-законов для S4 (CP4).

Модуль только читает состояние сессии и не мутирует его. Числовые характеристики
считаются через numpy/scipy; правила отбора — качественные (носитель, дискретность,
асимметрия/эксцесс, индекс дисперсии).
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass

import numpy as np
from scipy import stats

from core.domain.distributions import DistributionFamily
from core.domain.hypothesis import HypothesisCandidate
from core.domain.session import SessionState
from core.distributions.families import family_warnings, get_family
from core.enums import DistributionId, DistributionKind

logger = logging.getLogger(__name__)

_POSITIVE_ONLY: frozenset[DistributionId] = frozenset({
    DistributionId.POISSON,
    DistributionId.BINOMIAL,
    DistributionId.EXPONENTIAL,
    DistributionId.MAXWELL,
    DistributionId.FISHER,
    DistributionId.CHI2,
    DistributionId.GAMMA,
})
_INTEGER_ONLY: frozenset[DistributionId] = frozenset(
    {DistributionId.POISSON, DistributionId.BINOMIAL})
_INCLUDE_THRESHOLD = 0.30
_TOP_FALLBACK = 3
_MAXWELL_REFERENCE_CV = 0.42


def _warn(code: str, message: str) -> str:
    """Формирует предупреждение в формате ``"<код>: <текст>"``.

    Args:
        code: машиночитаемый код предупреждения.
        message: человекочитаемое пояснение.

    Returns:
        str: строка предупреждения.
    """
    return f"{code}: {message}"


@dataclass(frozen=True, slots=True)
class _Features:
    """Числовые характеристики выборки, используемые эвристиками."""

    n: int
    minimum: float
    maximum: float
    mean: float
    variance: float
    std: float
    skew: float
    kurt: float
    integer_valued: bool
    discrete_context: bool
    n_unique: int

    @property
    def cv(self) -> float:
        """Коэффициент вариации (``std / |mean|``).

        Returns:
            float: коэффициент вариации, 0.0 при нулевом среднем.
        """
        return self.std / abs(self.mean) if self.mean else 0.0

    @property
    def dispersion_index(self) -> float:
        """Относительное отклонение дисперсии от среднего (для Пуассона ≈ 0).

        Returns:
            float: ``|var - mean| / |mean|``.
        """
        return abs(self.variance - self.mean) / max(abs(self.mean), 1e-9)


def _features(state: SessionState) -> _Features | None:
    """Извлекает характеристики выборки из состояния сессии.

    Args:
        state: состояние сессии (читается, не изменяется).

    Returns:
        _Features | None: характеристики либо ``None``, если данных недостаточно.
    """
    values: np.ndarray | None = None
    if state.dataset is not None and state.dataset.values:
        values = np.asarray(state.dataset.values, dtype=float)
    elif state.variation is not None and state.variation.values:
        values = np.asarray(state.variation.values, dtype=float)
    if values is None or values.size < 2:
        return None

    mean = float(np.mean(values))
    variance = float(np.var(values, ddof=1))
    std = math.sqrt(max(variance, 0.0))
    if values.size >= 3 and std > 0:
        skew = float(stats.skew(values, bias=False))
        kurt = float(stats.kurtosis(values, fisher=True, bias=False))
    else:
        skew = 0.0
        kurt = 0.0
    skew = 0.0 if not math.isfinite(skew) else skew
    kurt = 0.0 if not math.isfinite(kurt) else kurt

    return _Features(
        n=int(values.size),
        minimum=float(np.min(values)),
        maximum=float(np.max(values)),
        mean=mean,
        variance=variance,
        std=std,
        skew=skew,
        kurt=kurt,
        integer_valued=bool(np.allclose(values, np.round(values))),
        discrete_context=bool(state.context.is_discrete)
        if state.context is not None else False,
        n_unique=int(np.unique(values).size),
    )


def _score_family(
    dist_id: DistributionId,
    family: DistributionFamily,
    features: _Features,
) -> tuple[float, list[str], list[str], bool]:
    """Оценивает согласованность закона с выборкой.

    Args:
        dist_id: идентификатор закона.
        family: описание семейства.
        features: характеристики выборки.

    Returns:
        tuple[float, list[str], list[str], bool]: балл (0…1), причины, предупреждения,
        допустим ли закон по носителю и дискретности.
    """
    reasons: list[str] = []
    warnings_list = list(family_warnings(dist_id))

    if dist_id in _POSITIVE_ONLY and features.minimum < 0.0:
        return 0.0, [f"минимум {features.minimum:g} вне носителя закона"
                     ], warnings_list, False
    if dist_id in _INTEGER_ONLY and not features.integer_valued:
        return 0.0, ["наблюдения не целочисленные"], warnings_list, False

    score = 0.5
    if features.discrete_context and dist_id not in _INTEGER_ONLY:
        score *= 0.5
        reasons.append("контекст указывает на дискретную величину")

    cv = features.cv
    if dist_id is DistributionId.NORMAL:
        shape = math.exp(-(abs(features.skew) + abs(features.kurt)) / 3.0)
        score = 0.55 + 0.35 * shape
        reasons.append(
            f"асимметрия {features.skew:.2f}, эксцесс {features.kurt:.2f} (для нормального ≈ 0)"
        )
    elif dist_id is DistributionId.POISSON:
        index = features.dispersion_index
        score = 0.55 + 0.45 / (1.0 + index)
        reasons.append(
            f"индекс дисперсии |var-mean|/mean = {index:.2f} (для Пуассона ≈ 0)"
        )
    elif dist_id is DistributionId.BINOMIAL:
        if features.variance >= features.mean:
            score = 0.15
            reasons.append("var >= mean: биномиальный закон маловероятен")
        else:
            score = 0.35 + 0.45 * (
                1.0 - features.variance / max(features.mean, 1e-9))
            reasons.append(
                "var < mean (недодисперсия) согласуется с биномиальным законом"
            )
    elif dist_id is DistributionId.EXPONENTIAL:
        score = 0.30 + 0.50 * math.exp(-abs(cv - 1.0))
        reasons.append(
            f"коэффициент вариации {cv:.2f} (для показательного ≈ 1)")
    elif dist_id is DistributionId.MAXWELL:
        proximity = math.exp(-abs(cv - _MAXWELL_REFERENCE_CV) / 0.25)
        skew_factor = 1.0 if features.skew > 0.2 else 0.5
        score = 0.25 + 0.50 * proximity * skew_factor
        reasons.append(
            f"коэффициент вариации {cv:.2f} (для Максвелла ≈ {_MAXWELL_REFERENCE_CV:.2f})"
        )
    elif dist_id is DistributionId.FISHER:
        score = 0.10
        reasons.append(
            "закон отношения дисперсий: как модель сырых наблюдений почти не используется"
        )
    elif dist_id is DistributionId.CHI2:
        score = 0.30 + (0.20 if features.skew > 0.5 else
                        0.0) + (0.10 if cv < 1.0 else 0.0)
        reasons.append(
            f"правосторонняя асимметрия {features.skew:.2f}, CV {cv:.2f}")
    elif dist_id is DistributionId.GAMMA:
        score = 0.35 + (0.25 if features.skew > 0.0 else
                        0.0) + (0.15 if 0.3 < cv < 2.0 else 0.0)
        reasons.append(
            f"асимметрия {features.skew:.2f}, CV {cv:.2f} (гамма гибка по форме)"
        )

    bounded = min(max(score, 0.0), 1.0)
    return bounded, reasons, warnings_list, True


def score_candidate(dist_id: DistributionId, state: SessionState) -> float:
    """Возвращает балл эвристики для одного закона.

    Args:
        dist_id: идентификатор закона.
        state: состояние сессии (читается, не изменяется).

    Returns:
        float: балл в диапазоне 0…1 (0.0, если данных недостаточно).
    """
    features = _features(state)
    if features is None:
        logger.debug("эвристики: данных недостаточно для оценки %s", dist_id)
        return 0.0
    score, _, _, _ = _score_family(dist_id, get_family(dist_id), features)
    return score


def suggest_candidates(state: SessionState) -> list[HypothesisCandidate]:
    """Строит список кандидатов-законов с оценками эвристик.

    Args:
        state: состояние сессии (читается, не изменяется).

    Returns:
        list[HypothesisCandidate]: все 8 законов, отсортированные по убыванию балла;
        гарантированно не менее трёх кандидатов помечены ``included=True``
        (если закон допустим по носителю).
    """
    features = _features(state)
    if features is None:
        logger.info("эвристики: данных недостаточно, кандидаты не построены")
        return []

    scored: list[tuple[float, list[str], list[str], bool,
                       DistributionFamily]] = []
    for dist_id in DistributionId:
        family = get_family(dist_id)
        score, reasons, warnings_list, supported = _score_family(
            dist_id, family, features)
        scored.append((score, reasons, warnings_list, supported, family))

    scored.sort(key=lambda item: (-item[0], item[4].id.value))

    candidates: list[HypothesisCandidate] = []
    for position, (score, reasons, warnings_list, supported,
                   family) in enumerate(scored):
        included = supported and (score >= _INCLUDE_THRESHOLD
                                  or position < _TOP_FALLBACK)
        if included and score < _INCLUDE_THRESHOLD:
            reasons = [
                *reasons, "включён как кандидат из верхней тройки баллов"
            ]
        candidates.append(
            HypothesisCandidate(
                distribution=family.id,
                name=family.name,
                kind=family.kind,
                included=included,
                score=round(float(score), 6),
                reasons=reasons,
                warnings=warnings_list,
            ))

    logger.debug(
        "эвристики: %d кандидатов, включено %d",
        len(candidates),
        sum(1 for candidate in candidates if candidate.included),
    )
    return candidates


__all__ = ["score_candidate", "suggest_candidates"]

# TODO(contract): suggest_candidates не возвращает служебный «признак дискретности»
# отдельным полем — контекст берётся из state.context, как и предполагает §2.25.
