from typing import Sequence

from ttt.core.domain.distributions import DistributionFamily, ParameterEstimates, TheoreticalProbs


def interval_probs(family: DistributionFamily, params: ParameterEstimates,
                   bin_edges: Sequence[float]) -> TheoreticalProbs:
    ...


def discrete_probs(family: DistributionFamily, params: ParameterEstimates,
                   values: Sequence[float]) -> TheoreticalProbs:
    ...
