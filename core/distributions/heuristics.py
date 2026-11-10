from ttt.core.domain.hypothesis import HypothesisCandidate
from ttt.core.domain.session import SessionState
from ttt.core.enums import DistributionId


def suggest_candidates(state: SessionState) -> list[HypothesisCandidate]:
    """Автоотбор: носитель, дискретность, асимметрия/эксцесс, mean ≈ var для Пуассона."""


def score_candidate(dist_id: DistributionId, state: SessionState) -> float:
    ...
