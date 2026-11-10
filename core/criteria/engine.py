from ttt.core.domain.criteria import CriteriaResult, CriteriaSettings
from ttt.core.domain.session import SessionState
from ttt.core.enums import CriterionId, DistributionId


def evaluate_family(state: SessionState, dist_id: DistributionId,
                    settings: CriteriaSettings) -> list[CriteriaResult]:
    """Все запрошенные критерии для одного закона; χ² считается один раз и переиспользуется."""


def applicability(state: SessionState, dist_id: DistributionId,
                  criterion: CriterionId) -> tuple[bool, str | None]:
    """Причина неприменимости (KS для дискретного, χ² при <2 интервалах и т.п.)."""
