from ttt.core.domain.criteria import CriteriaResult, CriteriaSettings
from ttt.core.domain.distributions import TheoreticalFreqs


def run_pearson(freqs: TheoreticalFreqs,
                settings: CriteriaSettings) -> CriteriaResult:
    """scipy.stats.chisquare(f_obs, f_exp, ddof=m); m = число оценённых параметров."""
