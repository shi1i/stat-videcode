from typing import Sequence

from ttt.core.domain.distributions import DistributionFamily, ParameterEstimates, TheoreticalCDF


def theoretical_cdf(family: DistributionFamily, params: ParameterEstimates,
                    grid: Sequence[float]) -> TheoreticalCDF:
    ...


def step_cdf(family: DistributionFamily, params: ParameterEstimates,
             values: Sequence[float]) -> TheoreticalCDF:
    """Ступенчатая CDF для дискретных законов."""
