from scipy.stats import rv_continuous, rv_discrete

from ttt.core.domain.distributions import DistributionFamily
from ttt.core.enums import DistributionId, DistributionKind

FAMILIES: dict[DistributionId, DistributionFamily]


def get_family(dist_id: DistributionId) -> DistributionFamily:
    ...


def scipy_dist(dist_id: DistributionId) -> rv_continuous | rv_discrete:
    ...


def families_of(kind: DistributionKind) -> list[DistributionFamily]:
    ...


def family_warnings(dist_id: DistributionId) -> list[str]:
    """Статические предупреждения (Fisher — про дисперсии, χ²(k) — про малые выборки)."""
