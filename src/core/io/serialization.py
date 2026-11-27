"""Сериализация состояния сессии и приведение значений к JSON-нативному виду."""

from __future__ import annotations

import json
import logging
import math
from datetime import date, datetime
from enum import Enum
from pathlib import Path
from typing import Any
from collections.abc import Mapping

import numpy as np
from pydantic import BaseModel, ValidationError

from core.domain.session import SessionState
from core.errors import SerializationError

logger = logging.getLogger(__name__)


def to_jsonable(obj: Any) -> Any:
    """Рекурсивно приводит значение к JSON-нативному виду.

    Args:
        obj: произвольное значение (модель, enum, дата, numpy, словарь, список).

    Returns:
        Any: значение, пригодное для ``json.dumps``.

    Raises:
        TypeError: если тип не поддерживается.
    """
    match obj:
        case None:
            return None
        case bool() | int() | str():
            return obj
        case float():
            return obj if math.isfinite(obj) else None
        case BaseModel():
            return obj.model_dump(mode="json")
        case Enum():
            return obj.value
        case datetime() | date():
            return obj.isoformat()
        case Path():
            return str(obj)
        case np.ndarray():
            return [to_jsonable(item) for item in obj.tolist()]
        case np.generic():
            return to_jsonable(obj.item())
        case Mapping():
            return {str(key): to_jsonable(value) for key, value in obj.items()}
        case set() | frozenset():
            return sorted(to_jsonable(item) for item in obj)
        case list() | tuple():
            return [to_jsonable(item) for item in obj]
        case bytes():
            return obj.hex()
        case _:
            raise TypeError(
                f"значение типа {type(obj)!r} не приводится к JSON")


def dump_session(state: SessionState) -> str:
    """Сериализует состояние сессии в JSON.

    Args:
        state: состояние сессии.

    Returns:
        str: JSON-представление (``SessionState.to_json()``).
    """
    return state.to_json()


def load_session(raw: str) -> SessionState:
    """Восстанавливает состояние сессии из JSON.

    Args:
        raw: JSON-строка снимка.

    Returns:
        SessionState: провалидированное состояние.

    Raises:
        SerializationError: если JSON некорректен или схема не поддерживается.
    """
    try:
        return SessionState.from_json(raw)
    except (ValidationError, ValueError, json.JSONDecodeError) as exc:
        logger.info("load_session: не удалось разобрать снимок сессии")
        raise SerializationError(
            f"не удалось восстановить сессию: {exc}") from exc


def save_session(state: SessionState, path: str | Path) -> Path:
    """Записывает состояние сессии в файл.

    Args:
        state: состояние сессии.
        path: путь назначения.

    Returns:
        Path: путь записанного файла.

    Raises:
        SerializationError: если файл не удалось записать.
    """
    target = Path(path)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(dump_session(state), encoding="utf-8")
    except OSError as exc:
        raise SerializationError(
            f"не удалось записать сессию в {target}: {exc}") from exc
    logger.debug("сессия сохранена: %s", target)
    return target


def read_session(path: str | Path) -> SessionState:
    """Читает состояние сессии из файла.

    Args:
        path: путь к JSON-снимку.

    Returns:
        SessionState: провалидированное состояние.

    Raises:
        SerializationError: если файл отсутствует или не разбирается.
    """
    source = Path(path)
    try:
        raw = source.read_text(encoding="utf-8")
    except OSError as exc:
        raise SerializationError(
            f"не удалось прочитать {source}: {exc}") from exc
    return load_session(raw)


__all__ = [
    "dump_session",
    "load_session",
    "read_session",
    "save_session",
    "to_jsonable",
]
