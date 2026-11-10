from ttt.core.domain.criteria import CriteriaResult, CriteriaSettings


def run_romanovsky(chi2: float, dof: int,
                   settings: CriteriaSettings) -> CriteriaResult:
    """R = (χ² − k) / sqrt(2k); |R| < 3 — гипотеза не отвергается."""
