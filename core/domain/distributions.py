from typing import Any

from pydantic import BaseModel

from ttt.core.enums import DistributionKind


class DistributionFamily(BaseModel):
    """Описание семейства: id, имя, scipy-класс, тип, имена параметров, носитель, предупреждения."""
    scipy_name: str
    kind: DistributionKind
    param_names: tuple[str, ...]
    support: tuple[float | None, float | None]
    fit_kwargs: dict[str, Any]
    warnings: list[str]


class ParameterEstimates(BaseModel):
    """Результат scipy.stats.fit: params, фиксированные аргументы, успех, loglik, warnings."""

    @property
    def scipy_args(self) -> tuple[float, ...]:
        ...

    @property
    def n_estimated(self) -> int:
        ...


class TheoreticalCDF(BaseModel):
    """Теоретическая CDF на сетке x; для дискретных — ступенчатая."""


class TheoreticalProbs(BaseModel):
    """Вероятности попадания в интервалы S3 с флагами объединения."""


class TheoreticalFreqs(BaseModel):
    """Ожидаемые частоты n·p, наблюдаемые частоты, объединённые интервалы."""
