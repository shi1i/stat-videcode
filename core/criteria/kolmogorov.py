from ttt.core.domain.criteria import CriteriaResult, CriteriaSettings
from ttt.core.domain.dataset import Dataset
from ttt.core.domain.distributions import DistributionFamily, ParameterEstimates


def run_kolmogorov(dataset: Dataset, family: DistributionFamily,
                   params: ParameterEstimates,
                   settings: CriteriaSettings) -> CriteriaResult:
    """scipy.stats.kstest(data, dist.cdf, args=params); для дискретных applicable=False."""
