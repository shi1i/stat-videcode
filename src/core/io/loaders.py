"""Загрузчики данных: CSV, JSON, list, ndarray, автоопределение источника."""

from __future__ import annotations

import json
import logging
import math
from pathlib import Path
from typing import Any, Sequence

import numpy as np
import pandas as pd

from core.domain.dataset import Dataset
from core.enums import DatasetSource

logger = logging.getLogger(__name__)

_JSON_VALUE_KEYS: tuple[str, ...] = ("values", "data", "observations")
_MISSING_TOKENS: frozenset[str] = frozenset(
    {"", "na", "n/a", "nan", "none", "null", "-"})


def _coerce_float(value: Any) -> float | None:
    """Приводит одно значение к float, распознавая пропуски.

    Args:
        value: исходное значение (число, строка, ``None``).

    Returns:
        float | None: конечное число либо ``None``, если значение — пропуск.
    """
    if value is None:
        return None
    if isinstance(value, bool):
        return float(value)
    if isinstance(value, (int, float, np.integer, np.floating)):
        number = float(value)
        return number if math.isfinite(number) else None
    text = str(value).strip()
    if text.lower() in _MISSING_TOKENS:
        return None
    try:
        number = float(text.replace(",", "."))
    except ValueError:
        return None
    return number if math.isfinite(number) else None


def _split_values(raw: Sequence[Any]) -> tuple[list[float], int]:
    """Разделяет последовательность на числа и число пропусков.

    Args:
        raw: исходная последовательность значений.

    Returns:
        tuple[list[float], int]: конечные числа и количество пропусков.
    """
    values: list[float] = []
    missing = 0
    for item in raw:
        number = _coerce_float(item)
        if number is None:
            missing += 1
            continue
        values.append(number)
    return values, missing


def parse_values(raw: Sequence[Any]) -> list[float]:
    """Приводит смешанную последовательность к списку конечных чисел.

    Пропуски (``None``, NaN, пустые строки, ``"nan"``) отбрасываются; их число
    доступно через ``Dataset.missing_count`` у загрузчиков.

    Args:
        raw: последовательность произвольных значений.

    Returns:
        list[float]: конечные числа в исходном порядке.

    Raises:
        ValueError: если не удалось извлечь ни одного числа.
    """
    values, missing = _split_values(raw)
    if not values:
        raise ValueError("не удалось извлечь ни одного числового значения")
    if missing:
        logger.debug("parse_values: отброшено пропусков — %d", missing)
    return values


def load_list(values: Sequence[float], *, name: str = "data") -> Dataset:
    """Создаёт набор данных из последовательности значений.

    Args:
        values: наблюдения (числа или строки с числами).
        name: имя набора данных.

    Returns:
        Dataset: провалидированный набор данных.

    Raises:
        ValueError: если после фильтрации не осталось наблюдений.
    """
    parsed, missing = _split_values(list(values))
    if not parsed:
        raise ValueError("список значений пуст или не содержит чисел")
    return Dataset.from_values(parsed,
                               name=name,
                               source=DatasetSource.LIST,
                               missing_count=missing)


def load_ndarray(arr: np.ndarray) -> Dataset:
    """Создаёт набор данных из массива NumPy.

    Args:
        arr: одномерный (или приводимый к одномерному) массив чисел.

    Returns:
        Dataset: провалидированный набор данных.

    Raises:
        ValueError: если массив пуст или не числовой.
    """
    array = np.asarray(arr)
    if array.ndim != 1:
        array = array.reshape(-1)
    if array.size == 0:
        raise ValueError("массив не содержит данных")
    if not np.issubdtype(array.dtype, np.number):
        raise ValueError(
            f"массив должен быть числовым, получен dtype={array.dtype}")
    flat = array.astype(float).tolist()
    missing = int(np.sum(~np.isfinite(np.asarray(flat, dtype=float))))
    cleaned = [float(item) for item in flat if math.isfinite(float(item))]
    if not cleaned:
        raise ValueError("массив не содержит конечных чисел")
    return Dataset.from_values(cleaned,
                               name="array",
                               source=DatasetSource.NDARRAY,
                               missing_count=missing)


def load_csv(
    path: str | Path,
    *,
    column: str | int | None = None,
    config: Any | None = None,
) -> Dataset:
    """Загружает наблюдения из CSV-файла.

    Args:
        path: путь к CSV-файлу.
        column: имя или индекс колонки; ``None`` — первая числовая колонка.
        config: конфигурация сессии (не используется, оставлена для единой сигнатуры).

    Returns:
        Dataset: провалидированный набор данных.

    Raises:
        FileNotFoundError: если файл отсутствует.
        ValueError: если колонка не найдена или в ней нет чисел.
    """
    source = Path(path)
    if not source.exists():
        raise FileNotFoundError(f"CSV-файл не найден: {source}")
    frame = pd.read_csv(source)

    if column is None:
        numeric = [
            name for name in frame.columns
            if pd.api.types.is_numeric_dtype(frame[name])
        ]
        if not numeric:
            numeric_frame = frame.apply(pd.to_numeric, errors="coerce")
            numeric = [
                name for name in numeric_frame.columns
                if numeric_frame[name].notna().any()
            ]
            if not numeric:
                raise ValueError(f"в {source} нет числовых колонок")
            series = numeric_frame[numeric[0]]
        else:
            series = frame[numeric[0]]
        if len(numeric) > 1:
            logger.info("load_csv: выбрана колонка %r из %d числовых",
                        numeric[0], len(numeric))
    elif isinstance(column, int):
        if column >= frame.shape[1] or column < -frame.shape[1]:
            raise ValueError(
                f"индекс колонки {column} вне диапазона (колонок: {frame.shape[1]})"
            )
        series = pd.to_numeric(frame.iloc[:, column], errors="coerce")
    else:
        if column not in frame.columns:
            raise ValueError(
                f"колонка {column!r} отсутствует; доступны: {list(frame.columns)}"
            )
        series = pd.to_numeric(frame[column], errors="coerce")

    raw = series.tolist()
    parsed, missing = _split_values(raw)
    if not parsed:
        raise ValueError(f"колонка {column!r} не содержит числовых значений")
    name = column if isinstance(column, str) else source.stem
    return Dataset.from_values(
        parsed,
        name=str(name),
        source=DatasetSource.CSV,
        variable_name=column if isinstance(column, str) else None,
        missing_count=missing,
        source_path=str(source),
    )


def load_json(path: str | Path, *, key: str | None = None) -> Dataset:
    """Загружает наблюдения из JSON-файла.

    Args:
        path: путь к JSON-файлу.
        key: ключ со списком наблюдений; ``None`` — первый из ``values``/``data``/``observations``.

    Returns:
        Dataset: провалидированный набор данных.

    Raises:
        FileNotFoundError: если файл отсутствует.
        ValueError: если структура файла не распознана.
    """
    source = Path(path)
    if not source.exists():
        raise FileNotFoundError(f"JSON-файл не найден: {source}")
    payload = json.loads(source.read_text(encoding="utf-8"))

    raw: Any = payload
    if isinstance(payload, dict):
        if key is not None:
            if key not in payload:
                raise ValueError(
                    f"ключ {key!r} отсутствует; доступны: {list(payload)}")
            raw = payload[key]
        else:
            for candidate in _JSON_VALUE_KEYS:
                if candidate in payload:
                    raw = payload[candidate]
                    break
            else:
                numeric_keys = [
                    name for name in payload
                    if isinstance(payload[name], (int, float))
                ]
                if numeric_keys:
                    raw = {name: payload[name] for name in numeric_keys}
                else:
                    raise ValueError(
                        f"в {source} нет списка наблюдений; ожидался один из ключей {_JSON_VALUE_KEYS}"
                    )

    if isinstance(raw, dict):
        parsed, missing = _split_values(list(raw.values()))
    elif isinstance(raw, (list, tuple)):
        parsed, missing = _split_values(list(raw))
    else:
        raise ValueError(
            f"неподдерживаемая структура JSON: {type(raw).__name__}")

    if not parsed:
        raise ValueError(f"в {source} не найдено числовых наблюдений")
    return Dataset.from_values(
        parsed,
        name=key or source.stem,
        source=DatasetSource.JSON,
        missing_count=missing,
        source_path=str(source),
    )


def load_any(source: Any, *, config: Any | None = None) -> Dataset:
    """Загружает данные, определяя формат источника.

    Args:
        source: путь к CSV/JSON, список, кортеж или ``numpy.ndarray``.
        config: конфигурация сессии (пробрасывается в загрузчики).

    Returns:
        Dataset: провалидированный набор данных.

    Raises:
        ValueError: если тип источника не поддерживается.
        FileNotFoundError: если файл отсутствует.
    """
    match source:
        case Dataset():
            return source
        case np.ndarray():
            return load_ndarray(source)
        case list() | tuple():
            return load_list(source)
        case Path():
            kind = source.suffix.lower()
        case str() as s:
            path = Path(s)
            kind = path.suffix.lower()
            if kind not in {".csv", ".json"}:
                logger.debug(
                    "load_any: строка без расширения, трактуется как JSON-массив"
                )
                try:
                    return load_list(json.loads(s))
                except (json.JSONDecodeError, ValueError) as exc:
                    raise ValueError(
                        f"источник {s!r} не является путём к файлу или JSON-массивом: {exc}"
                    ) from exc
            source = path
        case _:
            raise ValueError(
                f"неподдерживаемый тип источника данных: {type(source).__name__}"
            )
    match kind:
        case ".csv":
            return load_csv(source, config=config)
        case ".json":
            return load_json(source)
        case _:
            raise ValueError(
                f"неподдерживаемое расширение файла: {kind!r} (ожидалось .csv или .json)"
            )


__all__ = [
    "load_any",
    "load_csv",
    "load_json",
    "load_list",
    "load_ndarray",
    "parse_values",
]
