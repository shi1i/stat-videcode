"""Подгонка параметров законов через ``scipy.stats.fit`` (S5).

Ручных MLE-формул нет: все оценки приходят из ``scipy.stats.fit``. Своё — только
разрешение границ (``floc``/``fscale`` → ``bounds``, конечные границы для дискретных
и shape-параметров), ``n`` биномиального закона и безопасная проверка конечности
оценок.
"""

from __future__ import annotations

import logging
import math
from functools import partial
from typing import Iterable, Sequence

import numpy as np
from scipy import optimize, stats

from core.domain.config import Config
from core.domain.distributions import DistributionFamily, ParameterEstimates
from core.distributions.families import family_warnings, scipy_dist
from core.enums import DistributionId
from core.errors import CoreError, StageExecutionError

logger = logging.getLogger(__name__)

_Bounds = dict[str, tuple[float, float]]

#: Запас от наблюдаемого максимума для верхней границы mu закона Пуассона.
_POISSON_MU_MARGIN = 3.0
#: Границы p биномиального закона: строго внутри (0, 1), иначе scipy отвергает bounds.
_BINOMIAL_P_BOUNDS: tuple[float, float] = (1e-6, 1.0 - 1e-6)
_MIN_POISSON_UPPER = 1.0

#: Консервативные границы shape-параметров (домен (0, +inf) усечён с двух сторон).
_SHAPE_BOUNDS: tuple[float, float] = (1e-3, 1e5)
#: Границы для аварийного расширения (когда scipy отверг исходные bounds).
_FALLBACK_LOC_BOUNDS: tuple[float, float] = (-1e6, 1e6)
_FALLBACK_SCALE_BOUNDS: tuple[float, float] = (1e-6, 1e6)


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


def _to_float(value: object) -> float | None:
    """Безопасно приводит значение к ``float``.

    ``scipy.stats.fit`` может вернуть ``float``, ``np.inf``, 0-d ``object``-массив
    или ``None``. ``float()`` корректно разворачивает 0-d массив и отказывается
    от массивов с более чем одним элементом.

    Args:
        value: произвольное значение.

    Returns:
        float | None: число либо ``None``, если приведение невозможно.
    """
    if value is None:
        return None
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None


def _to_loglik(nllf: object) -> float | None:
    """Превращает ``FitResult.nllf`` в ``loglik`` или ``None``.

    Args:
        nllf: значение ``FitResult.nllf`` (``float``, ``np.inf``, 0-d ``object``-массив
            или ``None``).

    Returns:
        float | None: ``-nllf`` для конечного числа, иначе ``None``.
    """
    value = _to_float(nllf)
    if value is None or not math.isfinite(value):
        return None
    return -value


def _default_bounds(family: DistributionFamily, values: np.ndarray) -> _Bounds:
    """Строит конечные границы параметров для ``scipy.stats.fit``.

    ``scipy.stats.fit`` (и особенно ``differential_evolution`` в роли оптимизатора)
    требует конечных границ; домен shape-параметров ``(0, +inf)`` приходится усекать.

    Args:
        family: описание семейства.
        values: наблюдения (массив, возможно пустой).

    Returns:
        _Bounds: границы параметров; для непрерывных законов без shape-параметров —
        пустой словарь.
    """
    if family.id is DistributionId.POISSON:
        max_value = float(np.max(values)) if values.size else 0.0
        upper = max(_POISSON_MU_MARGIN * max_value, _MIN_POISSON_UPPER)
        return {"mu": (0.0, upper)}
    if family.id is DistributionId.BINOMIAL:
        return {"p": _BINOMIAL_P_BOUNDS}
    if family.id is DistributionId.GAMMA:
        return {"a": _SHAPE_BOUNDS}
    if family.id is DistributionId.FISHER:
        return {"dfn": _SHAPE_BOUNDS, "dfd": _SHAPE_BOUNDS}
    if family.id is DistributionId.CHI2:
        return {"df": _SHAPE_BOUNDS}
    return {}


def _fallback_bounds(
    family: DistributionFamily,
    bounds: _Bounds | None,
    fixed: dict[str, float],
) -> _Bounds:
    """Расширяет границы, если scipy отверг исходные.

    Args:
        family: описание семейства.
        bounds: текущие границы (могут быть ``None``).
        fixed: зафиксированные параметры.

    Returns:
        _Bounds: границы со всеми свободными параметрами внутри конечных интервалов.
    """
    relaxed: _Bounds = dict(bounds or {})
    if family.is_discrete:
        relaxed.setdefault("loc", (0.0, 0.0))
    else:
        if "loc" not in fixed:
            relaxed.setdefault("loc", _FALLBACK_LOC_BOUNDS)
        if "scale" not in fixed:
            relaxed.setdefault("scale", _FALLBACK_SCALE_BOUNDS)
    for name in family.param_names:
        if name in fixed or name in relaxed:
            continue
        relaxed[name] = _SHAPE_BOUNDS
    return relaxed


def _is_bounds_error(exc: BaseException) -> bool:
    """Определяет, жалуется ли исключение на границы/домен.

    Args:
        exc: исключение из ``scipy.stats.fit``.

    Returns:
        bool: ``True``, если причина похожа на проблему границ.
    """
    text = str(exc).lower()
    return "bound" in text or "finite" in text or "domain" in text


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

    Raises:
        ValueError: если ``n`` биномиального закона меньше наблюдённого максимума.
    """
    bounds = _default_bounds(family, values)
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
                key,
                value,
            )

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


def _check_finite_params(family: DistributionFamily,
                         params: dict[str, float]) -> None:
    """Проверяет конечность оценённых параметров.

    Проверяются только значения, приводимые к ``float``: ``None`` и нечисловые
    объекты пропускаются. ``np.isfinite`` на сырых ``result.params`` не используется —
    для дискретных законов массив бывает ``object``-типа.

    Args:
        family: описание семейства (для сообщения об ошибке).
        params: словарь ``имя → значение`` после подгонки.

    Raises:
        StageExecutionError: если среди числовых параметров есть ``inf``/``NaN``
            (``code="fit_non_finite_params"``).
    """
    invalid: list[str] = []
    for name, value in params.items():
        number = _to_float(value)
        if number is None:
            if value is not None:
                logger.debug("параметр %s закона %s не приводится к float: %r",
                             name, family.id, value)
            continue
        if not math.isfinite(number):
            invalid.append(f"{name}={number!r}")
    if invalid:
        raise StageExecutionError(
            f"подгонка {family.id.value} дала нечисловые параметры: {', '.join(invalid)}",
            code="fit_non_finite_params",
            distribution=family.id.value,
            invalid=invalid,
        )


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
        StageExecutionError: если оценки содержат ``inf``/``NaN``
            (``code="fit_non_finite_params"``).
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
    except Exception as exc:  # noqa: BLE001 - разбор причины ниже
        if not _is_bounds_error(exc):
            logger.warning("подгонка %s не удалась: %s", family.id, exc)
            raise RuntimeError(
                f"подгонка {family.id!r} не удалась: {exc}") from exc
        relaxed = _fallback_bounds(family, bounds, fixed)
        logger.warning(
            "подгонка %s: scipy отверг границы (%s); повтор с расширенными границами",
            family.id,
            exc,
        )
        try:
            result = _call_scipy_fit(dist, data, relaxed, config)
        except Exception as exc2:  # noqa: BLE001
            logger.warning(
                "подгонка %s не удалась и с расширенными границами: %s",
                family.id, exc2)
            raise RuntimeError(
                f"подгонка {family.id!r} не удалась даже с расширенными границами: {exc2}"
            ) from exc2
        bounds = relaxed
        if relaxed.get("loc") == (0.0, 0.0):
            fixed.setdefault("loc", 0.0)
        warnings_list.append(
            _warn("fit_bounds_relaxed",
                  "исходные границы отвергнуты scipy: применены расширенные"))

    raw_params = tuple(float(value) for value in np.atleast_1d(result.params))
    names = _param_names(family, len(raw_params), warnings_list)
    params = dict(zip(names, raw_params))

    if family.id is DistributionId.BINOMIAL and "n" in params:
        params["n"] = float(int(round(params["n"])))
        fixed["n"] = params["n"]

    _check_finite_params(family, params)

    success = bool(getattr(result, "success", True))
    loglik = _to_loglik(getattr(result, "nllf", None))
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
        для упавших подгонок — ``success=False``, пустые ``params`` и предупреждение
        с кодом причины (``fit_failed``, ``fit_non_finite_params``, …).
    """
    data = np.asarray(values, dtype=float)
    estimates: dict[DistributionId, ParameterEstimates] = {}
    for family in families:
        try:
            estimates[family.id] = fit_family(family,
                                              data,
                                              config=config,
                                              n_hint=n_hint)
        except CoreError as exc:
            logger.warning("подгонка %s пропущена: %s", family.id, exc.message)
            estimates[family.id] = ParameterEstimates(
                distribution=family.id,
                params={},
                fixed={},
                success=False,
                loglik=None,
                method="scipy.stats.fit",
                warnings=_dedupe([
                    *family_warnings(family.id),
                    _warn(exc.code, exc.message)
                ]),
            )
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
