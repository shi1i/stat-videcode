from typing import Sequence

from ttt.core.domain.config import Config
from ttt.core.domain.distributions import DistributionFamily, ParameterEstimates
from ttt.core.enums import DistributionId


def fit_family(family: DistributionFamily,
               values: Sequence[float],
               *,
               config: Config,
               n_hint: int | None = None) -> ParameterEstimates:
    """scipy.stats.fit с fit_kwargs семейства; для binomial — bounds={'n': (n, n)}."""


def fit_all(
        families: Sequence[DistributionFamily],
        values: Sequence[float],
        *,
        config: Config,
        n_hint: int | None = None) -> dict[DistributionId, ParameterEstimates]:
    ...


def fit_warnings(est: ParameterEstimates) -> list[str]:
    """Предупреждения по итогам подгонки (фиксированный loc, мало данных, граница параметра)."""
