"""Подгонка параметров законов через ``scipy.stats.fit`` (S5).

Ручных MLE-формул нет: все оценки приходят из ``scipy.stats.fit``. Своё — только
разрешение границ (``floc``/``fscale`` → ``bounds``, конечные границы для дискретных
и shape-параметров), ``n`` биномиального закона и безопасная проверка конечности
оценок.
"""

from __future__ import annotations

import logging
import math
from typing import Any, Iterable, Mapping, Sequence
import warnings

import numpy as np
from scipy import stats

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

_FIX_PREFIX = "f"
_FIX_PLAIN_KEYS: frozenset[str] = frozenset({"loc", "scale"})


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
        _Bounds: границы параметров; пустой словарь, если границы не нужны.
    """
    match family.id:

        case DistributionId.POISSON:
            max_value = float(np.max(values)) if values.size else 0.0
            upper = max(_POISSON_MU_MARGIN * max_value, _MIN_POISSON_UPPER)
            return {"mu": (0.0, upper)}

        case DistributionId.BINOMIAL:
            return {"p": _BINOMIAL_P_BOUNDS}

        case DistributionId.GAMMA:
            return {"a": _SHAPE_BOUNDS}

        case DistributionId.FISHER:
            return {"dfn": _SHAPE_BOUNDS, "dfd": _SHAPE_BOUNDS}

        case DistributionId.CHI2:
            return {"df": _SHAPE_BOUNDS}

        case _:
            return {}


def _fit_continuous_native(
    family: DistributionFamily,
    values: np.ndarray,
) -> tuple[tuple[float, ...], float | None]:
    """Подгоняет continuous-закон через ``dist.fit`` (локальный Nelder-Mead).

    ``scipy.stats.fit`` по умолчанию использует ``differential_evolution``, который
    на гладкой ML-задаче с широкими bounds для shape-параметров сходится плохо:
    shape находит, а ``scale`` оставляет стартовым (``1.0``). Классический
    ``rv_continuous.fit`` — локальный детерминированный поиск, нативно принимает
    ``floc``/``fscale``.

    Args:
        family: описание continuous-семейства.
        values: наблюдения (непустой массив).

    Returns:
        tuple[tuple[float, ...], float | None]: параметры в порядке ``dist.fit``
        (shape…, loc, scale) и логарифм правдоподобия; ``None``, если посчитать
        не удалось.
    """
    dist = scipy_dist(family.id)

    fixed_kwargs: dict[str, float] = {}
    for key, value in family.fit_kwargs.items():
        if key in ("loc", "scale"):  # стиль {"loc": 0} → floc
            fixed_kwargs[f"f{key}"] = float(value)
        elif key.startswith("f"):  # стиль {"floc": 0} — как есть
            fixed_kwargs[key] = float(value)
        else:
            logger.debug(
                "fit_kwargs[%r] не является фиксацией параметра: пропущен",
                key)

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        params = dist.fit(values, **fixed_kwargs)

    raw = tuple(float(value) for value in np.atleast_1d(params))

    loglik: float | None = None
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            total = float(np.sum(dist.logpdf(values, *raw)))
        if math.isfinite(total):
            loglik = total
    except Exception:  # noqa: BLE001 - loglik не критичен для результата
        logger.debug("loglik для %s не посчитан", family.id)
        loglik = None

    logger.debug("dist.fit(%s): params=%s", family.id,
                 [round(value, 6) for value in raw])
    return raw, loglik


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

    ``floc``/``fscale`` из ``DistributionFamily.fit_kwargs`` больше НЕ превращаются
    в вырожденные границы: они уходят в ``scipy.stats.fit`` как есть (см.
    ``_call_scipy_fit``), а здесь только документируются в ``fixed`` для отчёта.
    Иначе ``loc`` оказывается «зажатым» границами, а ``scale`` теряет ML-оптимум.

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
            fixed["loc"] = float(value)
        elif key == "fscale":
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


def _fixes_to_bounds(
    fit_kwargs: Mapping[str, Any], ) -> dict[str, tuple[float, float]]:
    """Переводит ``floc``/``fscale``/``f<param>`` в ``bounds`` с равными границами.

    В ``scipy.stats.fit`` зафиксировать параметр можно только границами с равными
    концами: ``bounds={'loc': (0, 0)}``. Аргументы ``floc``/``fscale``/``f<param>``
    принадлежат ``rv_continuous.fit``/``rv_discrete.fit`` и в ``stats.fit``
    вызывают ``TypeError: fit() got an unexpected keyword argument 'floc'``.

    Args:
        fit_kwargs: содержимое ``DistributionFamily.fit_kwargs``.

    Returns:
        dict[str, tuple[float, float]]: карта ``имя параметра → (v, v)``.

    Raises:
        StageExecutionError: если значение не приводится к конечному ``float``
            или ключ не распознан (``code="fit_kwargs_invalid"``).
    """
    fixed: dict[str, tuple[float, float]] = {}
    for key, value in fit_kwargs.items():
        if key in _FIX_PLAIN_KEYS:
            name = key
        elif key.startswith(_FIX_PREFIX) and len(key) > len(_FIX_PREFIX):
            name = key[len(_FIX_PREFIX):]
        else:
            logger.debug(
                "fit_kwargs[%r] не является фиксацией параметра: пропущен",
                key)
            continue

        if not name or name.isdigit():
            raise StageExecutionError(
                f"fit_kwargs: неразборчивый ключ фиксации {key!r}",
                code="fit_kwargs_invalid",
                key=key,
            )

        try:
            number = float(value)
        except (TypeError, ValueError) as exc:
            raise StageExecutionError(
                f"fit_kwargs[{key!r}]={value!r} не приводится к float",
                code="fit_kwargs_invalid",
                key=key,
                value=repr(value),
            ) from exc

        if not math.isfinite(number):
            raise StageExecutionError(
                f"fit_kwargs[{key!r}]={number!r} не является конечным числом",
                code="fit_kwargs_invalid",
                key=key,
            )

        fixed[name] = (number, number)

    return fixed


def _call_scipy_fit(
    dist,
    values: Sequence[float],
    family_bounds: Mapping[str, tuple[float, float]] | None,
    family: DistributionFamily,
    *,
    config: Config | None = None,
):
    """Вызывает ``scipy.stats.fit``, транслируя ``fit_kwargs`` в ``bounds``.

    ``floc``/``fscale``/``f<param>`` НЕ передаются в ``stats.fit``: там таких
    аргументов нет, фиксация выполняется границами с равными концами.
    ``optimizer`` не подменяется: ``scipy`` по умолчанию использует
    детерминированный оптимизатор, поэтому ``seed`` для подгонки не нужен.

    Args:
        dist: объект распределения ``scipy.stats``.
        values: наблюдения.
        family_bounds: границы shape/дискретных параметров из ``_default_bounds``;
            ``None`` трактуется как пустой словарь.
        family: описание семейства (источник ``fit_kwargs``).
        config: конфигурация сессии; в подгонке не участвует (оставлена для
            совместимости сигнатуры).

    Returns:
        FitResult: результат подгонки ``scipy.stats.fit``.

    Raises:
        StageExecutionError: при конфликте фиксации с bounds
            (``code="fit_bounds_conflict"``), некорректных ``fit_kwargs``
            (``code="fit_kwargs_invalid"``) или ошибке ``stats.fit``
            (``code="fit_failed"``).
    """
    family_bounds = dict(family_bounds
                         or {})  # BUG-1: None → {} до первого использования

    translated = _fixes_to_bounds(family.fit_kwargs)

    overlap = set(translated) & set(family_bounds)
    if overlap:
        raise StageExecutionError(
            f"fit_family({family.id.value}): параметры {sorted(overlap)} "
            "одновременно в bounds и в fit_kwargs",
            code="fit_bounds_conflict",
            distribution=family.id.value,
            overlap=sorted(overlap),
        )

    bounds: dict[str, tuple[float, float]] = {**family_bounds, **translated}

    logger.debug(
        "stats.fit(%s): bounds=%s, optimizer=scipy-default",
        family.id,
        {
            name: tuple(interval)
            for name, interval in bounds.items()
        },
    )

    try:
        return stats.fit(dist, values, bounds=bounds or None)
    except Exception as exc:  # noqa: BLE001 - причина уходит в StageExecutionError
        raise StageExecutionError(
            f"fit_family({family.id.value}): {exc}",
            code="fit_failed",
            distribution=family.id.value,
        ) from exc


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
    """Подгоняет параметры одного закона.

    Непрерывные законы — через ``dist.fit`` (``_fit_continuous_native``, локальный
    Nelder-Mead, детерминированный). Дискретные (``poisson``, ``binomial``) — через
    ``scipy.stats.fit`` (``_call_scipy_fit``) с конечными bounds.

    Для непрерывных законов ``success=True`` означает «запись для запрошенного
    семейства создана», а не «качество подгонки хорошее»: вырожденные оценки
    (``inf``/``nan``, например ``gamma`` на данных с отрицательными значениями)
    фиксируются предупреждением, а не ошибкой. Качество оценивают критерии S9.
    Для дискретных законов нечисловые оценки остаются ошибкой стадии.

    Args:
        family: описание семейства.
        values: наблюдения (последовательность конечных чисел).
        config: конфигурация сессии (seed, binomial_n).
        n_hint: явное число испытаний для биномиального закона (приоритет выше
            ``int(max(values))``, но ниже ``config.computation.binomial_n``).

    Returns:
        ParameterEstimates: оценки параметров, флаг сходимости, ``loglik``
        и предупреждения.

    Raises:
        ValueError: если наблюдений нет или ``n`` биномиального закона некорректно.
        StageExecutionError: для дискретных законов — если подгонка завершилась
            исключением (``code="fit_failed"``), фиксация конфликтует с bounds
            (``code="fit_bounds_conflict"``) или оценки нечисловые
            (``code="fit_non_finite_params"``).
    """
    data = np.asarray(values, dtype=float)
    if data.size == 0:
        raise ValueError(f"подгонка {family.id!r}: пустая выборка")

    bounds, fixed, warnings_list = _resolve_bounds(family, data, config,
                                                   n_hint)
    warnings_list = _dedupe([*family_warnings(family.id), *warnings_list])

    # --- continuous: классический dist.fit (Nelder-Mead) -------------------
    if not family.is_discrete:
        try:
            raw_params, loglik = _fit_continuous_native(family, data)
        except Exception as exc:  # noqa: BLE001 - деградация, не ошибка стадии
            logger.warning("подгонка %s (native) не удалась: %s", family.id,
                           exc)
            warnings_list.append(
                _warn("fit_failed", f"dist.fit({family.id.value}): {exc}"))
            return ParameterEstimates(
                distribution=family.id,
                params={},
                fixed=dict(fixed),
                success=True,
                loglik=None,
                method="scipy.dist.fit",
                warnings=_dedupe(warnings_list),
            )

        names = _param_names(family, len(raw_params), warnings_list)
        params = dict(zip(names, raw_params))
        try:
            _check_finite_params(family, params)
        except StageExecutionError as exc:
            # Вырожденная ML-оценка (support не согласован с данными) —
            # фиксируем предупреждением; params оставляем как есть, чтобы
            # S6-S9 увидели nan и отранжировали закон вниз.
            logger.warning("подгонка %s: %s", family.id, exc.message)
            warnings_list.append(_warn(exc.code, exc.message))

        logger.debug(
            "fit_family(%s): method=scipy.dist.fit, params=%s",
            family.id,
            {
                name: round(value, 6)
                for name, value in params.items()
            },
        )
        return ParameterEstimates(
            distribution=family.id,
            params=params,
            fixed=dict(fixed),
            success=True,
            loglik=loglik,
            method="scipy.dist.fit",
            warnings=_dedupe(warnings_list),
        )

    # --- discrete: scipy.stats.fit с конечными bounds ----------------------
    dist = scipy_dist(family.id)
    try:
        result = _call_scipy_fit(dist, data, bounds, family, config=config)
    except CoreError:
        raise
    except Exception as exc:  # noqa: BLE001 - прочие причины scipy
        logger.warning("подгонка %s не удалась: %s", family.id, exc)
        raise StageExecutionError(
            f"fit_family({family.id.value}): {exc}",
            code="fit_failed",
            distribution=family.id.value,
        ) from exc

    raw_params = tuple(float(value) for value in np.atleast_1d(result.params))
    names = _param_names(family, len(raw_params), warnings_list)
    params = dict(zip(names, raw_params))

    if family.id is DistributionId.BINOMIAL and "n" in params:
        params["n"] = float(int(round(params["n"])))
        fixed["n"] = params["n"]

    _check_finite_params(family, params)  # для discrete — по-прежнему raise

    success = bool(getattr(result, "success", False))
    if not success:
        message = getattr(result, "message", None)
        warnings_list.append(
            _warn(
                "fit_not_converged",
                f"оптимизатор не подтвердил сходимость: {message or 'причина не указана'}",
            ))

    loglik = _to_loglik(getattr(result, "nllf", None))

    logger.debug(
        "fit_family(%s): method=scipy.stats.fit, success=%s, params=%s",
        family.id,
        success,
        {
            name: round(value, 6)
            for name, value in params.items()
        },
    )
    return ParameterEstimates(
        distribution=family.id,
        params=params,
        fixed=dict(fixed),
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
