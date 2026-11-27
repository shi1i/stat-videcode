"""Теоретические вероятности попадания в интервалы (S7) через ``scipy``."""

from __future__ import annotations

import logging
from typing import Sequence

import numpy as np

from core.domain.distributions import DistributionFamily, ParameterEstimates, TheoreticalProbs
from core.distributions.families import scipy_dist

logger = logging.getLogger(__name__)

_PMF_HALF_BIN = 0.5


def interval_probs(
    family: DistributionFamily,
    params: ParameterEstimates,
    bin_edges: Sequence[float],
) -> TheoreticalProbs:
    """Считает вероятности интервалов как ``cdf(right) - cdf(left)``.

    Args:
        family: описание семейства.
        params: оценки параметров закона.
        bin_edges: возрастающие границы интервалов (как в S3/S8).

    Returns:
        TheoreticalProbs: вероятности по интервалам (длина = ``len(bin_edges) - 1``).

    Raises:
        ValueError: если границ меньше двух.
    """
    edges = np.asarray(bin_edges, dtype=float)
    if edges.size < 2:
        raise ValueError(
            "для расчёта вероятностей нужно минимум две границы интервалов")

    dist = scipy_dist(family.id)
    cdf_edges = np.asarray(dist.cdf(edges, *params.scipy_args), dtype=float)
    probs = np.diff(np.nan_to_num(cdf_edges, nan=0.0, posinf=1.0, neginf=0.0))
    probs = np.clip(probs, 0.0, 1.0)

    return TheoreticalProbs(
        distribution=family.id,
        bin_edges=[float(item) for item in edges],
        probs=[float(item) for item in probs],
        stepwise=family.is_discrete,
    )


def discrete_probs(
    family: DistributionFamily,
    params: ParameterEstimates,
    values: Sequence[float],
) -> TheoreticalProbs:
    """Считает вероятности отдельных значений дискретного закона (``dist.pmf``).

    Интервалы строятся как полуцелые окрестности значений (``v ± 0.5``), чтобы
    ``TheoreticalProbs`` оставался согласован с ``len(probs) == len(bin_edges) - 1``;
    сами вероятности берутся из ``pmf`` соответствующего значения.

    Args:
        family: описание семейства (ожидается дискретный закон).
        params: оценки параметров закона.
        values: наблюдаемые значения (сортируются и дедуплицируются).

    Returns:
        TheoreticalProbs: вероятности значений и границы окон, ``stepwise=True``.
    """
    x = np.unique(np.asarray(values, dtype=float))
    if x.size == 0:
        return TheoreticalProbs(distribution=family.id,
                                bin_edges=[],
                                probs=[],
                                stepwise=True)

    dist = scipy_dist(family.id)
    pmf = np.asarray(dist.pmf(x, *params.scipy_args), dtype=float)
    probs = np.clip(np.nan_to_num(pmf, nan=0.0, posinf=1.0, neginf=0.0), 0.0,
                    1.0)
    edges = np.concatenate(([x[0] - _PMF_HALF_BIN], x + _PMF_HALF_BIN))

    return TheoreticalProbs(
        distribution=family.id,
        bin_edges=[float(item) for item in edges],
        probs=[float(item) for item in probs],
        stepwise=True,
    )


__all__ = ["discrete_probs", "interval_probs"]
