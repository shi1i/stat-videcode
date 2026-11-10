from ttt.core.domain.criteria import CriteriaResult, CriteriaSettings


def run_yastremsky(chi2: float, dof: int, theta: float,
                   settings: CriteriaSettings) -> CriteriaResult:
    """I = (χ² − k) / sqrt(2k + 4θ); I < 3 — гипотеза не отвергается."""
