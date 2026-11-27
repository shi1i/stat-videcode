"""Теоретическая функция распределения (S6) через ``scipy`` (``dist.cdf``)."""

from __future__ import annotations

import logging
from typing import Sequence

import numpy as np

from core.domain.distributions import DistributionFamily, ParameterEstimates, TheoreticalCDF
from core.distributions.families import scipy_dist

logger = logging.getLogger(__name__)


def _cdf_values(family: DistributionFamily, params: ParameterEstimates,
                x: np.ndarray) -> np.ndarray:
    """Считает CDF закона в точках сетки.

    Args:
        family: описание семейства.
        params: оценки параметров.
        x: узлы сетки (float-массив).

    Returns:
        np.ndarray: значения CDF, приведённые к [0, 1] и очищенные от NaN.
    """
    dist = scipy_dist(family.id)
    raw = np.asarray(dist.cdf(x, *params.scipy_args), dtype=float)
    cleaned = np.nan_to_num(raw, nan=0.0, posinf=1.0, neginf=0.0)
    return np.clip(cleaned, 0.0, 1.0)


def theoretical_cdf(
    family: DistributionFamily,
    params: ParameterEstimates,
    grid: Sequence[float],
) -> TheoreticalCDF:
    """Строит теоретическую CDF на сетке.

    Args:
        family: описание семейства.
        params: оценки параметров закона.
        grid: узлы сетки (сортируются по возрастанию).

    Returns:
        TheoreticalCDF: значения CDF в узлах; ``stepwise=True`` для дискретных законов.
    """
    x = np.sort(np.asarray(grid, dtype=float))
    values = _cdf_values(family, params, x)
    return TheoreticalCDF(
        distribution=family.id,
        x=[float(item) for item in x],
        cdf=[float(item) for item in values],
        stepwise=family.is_discrete,
    )


def step_cdf(
    family: DistributionFamily,
    params: ParameterEstimates,
    values: Sequence[float],
) -> TheoreticalCDF:
    """Строит ступенчатую CDF для дискретного закона (узлы — уникальные значения).

    Args:
        family: описание семейства (ожидается дискретный закон).
        params: оценки параметров закона.
        values: значения, по которым строится ступенчатая функция (сортируются и дедуплицируются).

    Returns:
        TheoreticalCDF: CDF в уникальных значениях, ``stepwise=True``.
    """
    x = np.unique(np.asarray(values, dtype=float))
    cdf_values = _cdf_values(family, params, x)
    return TheoreticalCDF(
        distribution=family.id,
        x=[float(item) for item in x],
        cdf=[float(item) for item in cdf_values],
        stepwise=True,
    )


__all__ = ["step_cdf", "theoretical_cdf"]
