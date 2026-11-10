"""Подгонка параметров законов через ``scipy.stats.fit`` (S5).

Ручных MLE-формул нет: все оценки приходят из ``scipy.stats.fit``. Своё —
только разрешение границ (``floc``/``fscale`` → ``bounds``), ``n`` для биномиального
закона и предупреждения.
"""

from __future__ import annotations

import logging
from functools import partial
from typing import Iterable, Sequence

import numpy as np
from scipy import optimize, stats

from core.domain.config import Config
from core.domain.distributions import DistributionFamily, ParameterEstimates
from core.distributions.families import get_family, scipy_dist, family_warnings
from core.enums import DistributionId

logger = logging.getLogger(__name__)

_Bounds = dict[str, tuple[float, float]]


def _warn(code: str, message: str) -> str:
    """Формирует предупреждение в формате ``"<код>: <текст>"``.

    Args:
        code: машиночитаемый код предупреждения.
        message: человекочитаемое пояснение.

    Returns:
        str: строка предупреждения.
    """
    return f"{code}: {message}"


def _dedupe(items: Iterable[str]) -> list[str]:
    """Убирает дубликаты из последовательности, сохраняя порядок.

    Args:
        items: последовательность строк.

    Returns:
        list[str]: строки без повторов.
    """
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result


def _resolve_bounds(
    family: DistributionFamily,
    values: np.ndarray,
    config: Config,
    n_hint: int | None,
) -> tuple[_Bounds | None, dict[str, float], list[str]]:
    """Строит границы подгонки и перечень зафиксированных параметров.

    Args:
        family: описание семейства.
        values: наблюдения (непустой массив).
        config: конфигурация сессии.
        n_hint: явное число испытаний для биномиального закона.

    Returns:
        tuple[_Bounds | None, dict[str, float], list[str]]: границы для ``stats.fit``,
        зафиксированные параметры и предупреждения подгонки.
    """
    bounds: _Bounds = {}
    fixed: dict[str, float] = {}
    warnings_list: list[str] = []

    for key, value in family.fit_kwargs.items():
        if key == "floc":
            bounds["loc"] = (float(value), float(value))
            fixed["loc"] = float(value)
        elif key == "fscale":
            bounds["scale"] = (float(value), float(value))
            fixed["scale"] = float(value)
        else:
            logger.debug(
                "fit_kwargs[%r]=%r игнорируется: scipy.stats.fit не поддерживает ключ",
                key, value)

    if family.id is DistributionId.BINOMIAL:
        n_value = config.computation.binomial_n
        if n_value is None:
            n_value = n_hint
        if n_value is None:
            n_value = int(np.max(values)) if values.size else 0
            warnings_list.append(
                _warn(
                    "binom_n_inferred",
                    f"n биномиального закона не задано, принято n = int(max(values)) = {n_value}",
                ))
        n_int = int(n_value)
        if n_int < 1:
            raise ValueError(
                f"n биномиального закона должно быть >= 1, получено {n_int}")
        max_value = int(np.max(values)) if values.size else 0
        if max_value > n_int:
            raise ValueError(
                f"n={n_int} меньше максимального наблюдения {max_value}: биномиальный закон неприменим"
            )
        bounds["n"] = (float(n_int), float(n_int))
        fixed["n"] = float(n_int)

    return (bounds or None), fixed, warnings_list


def _call_scipy_fit(
    dist,
    values: np.ndarray,
    bounds: _Bounds | None,
    config: Config,
):
    """Вызывает ``scipy.stats.fit`` с воспроизводимым оптимизатором.

    Args:
        dist: объект распределения ``scipy.stats``.
        values: наблюдения.
        bounds: границы параметров.
        config: конфигурация сессии (источник ``seed``).

    Returns:
        FitResult: результат подгонки ``scipy.stats.fit``.
    """
    optimizer = partial(optimize.differential_evolution, seed=int(config.seed))
    try:
        return stats.fit(dist, values, bounds=bounds, optimizer=optimizer)
    except TypeError:
        logger.debug(
            "scipy.stats.fit не принял optimizer=...: повтор без фиксированного seed"
        )
        return stats.fit(dist, values, bounds=bounds)


def _param_names(family: DistributionFamily, count: int,
                 warnings_list: list[str]) -> tuple[str, ...]:
    """Согласует имена параметров семейства с числом оценок scipy.

    Args:
        family: описание семейства.
        count: число оценок, возвращённых ``scipy.stats.fit``.
        warnings_list: список предупреждений, пополняется при расхождении.

    Returns:
        tuple[str, ...]: имена параметров в порядке передачи в scipy.
    """
    if len(family.param_names) == count:
        return family.param_names
    warnings_list.append(
        _warn(
            "fit_param_names_mismatch",
            f"ожидалось {len(family.param_names)} параметров, scipy вернул {count}; "
            "использованы позиционные имена",
        ))
    return tuple(f"p{index}" for index in range(count))


def fit_family(
    family: DistributionFamily,
    values: Sequence[float],
    *,
    config: Config,
    n_hint: int | None = None,
) -> ParameterEstimates:
    """Подгоняет параметры одного закона через ``scipy.stats.fit``.

    Args:
        family: описание семейства.
        values: наблюдения (последовательность конечных чисел).
        config: конфигурация сессии (seed, binomial_n).
        n_hint: явное число испытаний для биномиального закона (приоритет выше
            ``int(max(values))``, но ниже ``config.computation.binomial_n``).

    Returns:
        ParameterEstimates: оценки параметров, флаги успеха, ``loglik`` и предупреждения.

    Raises:
        ValueError: если наблюдений нет или границы подгонки некорректны.
        RuntimeError: если ``scipy.stats.fit`` завершился исключением.
    """
    data = np.asarray(values, dtype=float)
    if data.size == 0:
        raise ValueError(f"подгонка {family.id!r}: пустая выборка")

    bounds, fixed, warnings_list = _resolve_bounds(family, data, config,
                                                   n_hint)
    warnings_list = _dedupe([*family_warnings(family.id), *warnings_list])
    dist = scipy_dist(family.id)

    try:
        result = _call_scipy_fit(dist, data, bounds, config)
    except Exception as exc:  # scipy может бросить ValueError/TypeError/RuntimeError
        logger.warning("подгонка %s не удалась: %s", family.id, exc)
        raise RuntimeError(
            f"подгонка {family.id!r} не удалась: {exc}") from exc

    raw_params = tuple(float(value) for value in np.atleast_1d(result.params))
    names = _param_names(family, len(raw_params), warnings_list)
    params = dict(zip(names, raw_params))

    if family.id is DistributionId.BINOMIAL and "n" in params:
        params["n"] = float(int(round(params["n"])))
        fixed["n"] = params["n"]

    success = bool(getattr(result, "success", True))
    nllf = getattr(result, "nllf", None)
    loglik = -float(nllf) if nllf is not None and np.isfinite(nllf) else None
    if not success:
        warnings_list.append(
            _warn("fit_not_converged", "оптимизатор не подтвердил сходимость"))

    return ParameterEstimates(
        distribution=family.id,
        params=params,
        fixed=fixed,
        success=success,
        loglik=loglik,
        method="scipy.stats.fit",
        warnings=_dedupe(warnings_list),
    )


def fit_all(
    families: Sequence[DistributionFamily],
    values: Sequence[float],
    *,
    config: Config,
    n_hint: int | None = None,
) -> dict[DistributionId, ParameterEstimates]:
    """Подгоняет параметры всех переданных законов.

    Args:
        families: последовательность описаний семейств.
        values: наблюдения.
        config: конфигурация сессии.
        n_hint: явное число испытаний для биномиального закона.

    Returns:
        dict[DistributionId, ParameterEstimates]: оценки по каждому закону;
        для упавших подгонок — ``success=False`` и пустые ``params``.
    """
    data = np.asarray(values, dtype=float)
    estimates: dict[DistributionId, ParameterEstimates] = {}
    for family in families:
        try:
            estimates[family.id] = fit_family(family,
                                              data,
                                              config=config,
                                              n_hint=n_hint)
        except (ValueError, RuntimeError) as exc:
            logger.warning("подгонка %s пропущена: %s", family.id, exc)
            estimates[family.id] = ParameterEstimates(
                distribution=family.id,
                params={},
                fixed={},
                success=False,
                loglik=None,
                method="scipy.stats.fit",
                warnings=_dedupe([
                    *family_warnings(family.id),
                    _warn("fit_failed", str(exc))
                ]),
            )
    return estimates


def fit_warnings(est: ParameterEstimates) -> list[str]:
    """Выводит предупреждения по итогам подгонки.

    Args:
        est: оценки параметров одного закона.

    Returns:
        list[str]: предупреждения (сходимость, зафиксированные параметры, вырожденность).
    """
    warnings_list = list(est.warnings)
    if not est.success:
        warnings_list.append(
            _warn("fit_not_converged", "оценки параметров недостоверны"))
    if "loc" in est.fixed:
        warnings_list.append(
            _warn("fit_loc_fixed",
                  f"параметр loc зафиксирован значением {est.fixed['loc']:g}"))
    if est.success and est.n_estimated == 0:
        warnings_list.append(
            _warn("fit_no_free_params",
                  "все параметры зафиксированы: подгонка вырождена"))
    return _dedupe(warnings_list)


__all__ = ["fit_all", "fit_family", "fit_warnings"]

# TODO(contract): ParameterEstimates не хранит объём выборки и границы поиска, поэтому
# предупреждения «малая выборка» и «параметр на границе» здесь не формируются —
# нужен либо n в ParameterEstimates, либо передача config.computation.min_sample_size.
