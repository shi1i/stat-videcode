"""Детерминированное хэширование параметров и входов стадий (sha256 над canonical JSON)."""

from __future__ import annotations

import hashlib
import json
import logging
from datetime import date, datetime
from enum import Enum
from pathlib import Path
from typing import Any
from collections.abc import Mapping

from pydantic import BaseModel

from core.enums import StageId

logger = logging.getLogger(__name__)


def _to_jsonable(obj: Any) -> Any:
    """Приводит произвольное значение к JSON-нативному виду.

    Args:
        obj: значение (pydantic-модель, enum, дата, множество, байты, …).

    Returns:
        Any: значение, пригодное для ``json.dumps``.

    Raises:
        TypeError: если тип не поддаётся приведению.
    """
    match obj:
        case None | bool() | int() | float() | str():
            return obj
        case BaseModel():
            return obj.model_dump(mode="json")
        case Enum():
            return obj.value
        case datetime() | date():
            return obj.isoformat()
        case Path():
            return str(obj)
        case Mapping():
            return {str(key): _to_jsonable(value) for key, value in obj.items()}
        case set() | frozenset():
            return sorted(_to_jsonable(item) for item in obj)
        case list() | tuple():
            return [_to_jsonable(item) for item in obj]
        case bytes():
            return obj.hex()
        case _:
            item = getattr(obj, "item", None)  # numpy-скаляры без импорта numpy
            if callable(item):
                return _to_jsonable(item())
            raise TypeError(
                f"значение типа {type(obj)!r} не сериализуется в канонический JSON")


def canonical_json(obj: Any) -> str:
    """Сериализует объект в детерминированный JSON.

    Args:
        obj: произвольное значение (см. ``_to_jsonable``).

    Returns:
        str: JSON с отсортированными ключами и без пробелов.
    """
    return json.dumps(
        _to_jsonable(obj),
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    )


def _sha256(payload: str) -> str:
    """Считает sha256 от строки в utf-8.

    Args:
        payload: строка-источник.

    Returns:
        str: шестнадцатеричный дайджест.
    """
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def compute_params_hash(params: Mapping[str, Any] | BaseModel | None) -> str:
    """Считает хэш пользовательских параметров стадии.

    Args:
        params: параметры CP (словарь или pydantic-модель); ``None`` трактуется как пустой.

    Returns:
        str: sha256 от канонического JSON параметров.
    """
    payload = {} if params is None else params
    return _sha256(canonical_json(payload))


def compute_input_hash(
    stage_id: StageId,
    params: Mapping[str, Any] | BaseModel | None,
    upstream_hashes: Mapping[StageId, str],
    payload_digest: str | None = None,
) -> str:
    """Считает хэш входов стадии: стадия + параметры + хэши предков + дайджест данных.

    Args:
        stage_id: идентификатор стадии.
        params: параметры CP стадии.
        upstream_hashes: ``input_hash`` непосредственных (или всех) предков.
        payload_digest: необязательный дайджест внешних данных (например, набора данных S1).

    Returns:
        str: sha256 от канонического JSON составного входа.
    """
    payload = {
        "stage":
        stage_id.value if isinstance(stage_id, StageId) else str(stage_id),
        "params": {} if params is None else params,
        "upstream": {
            (key.value if isinstance(key, StageId) else str(key)): value
            for key, value in sorted(
                upstream_hashes.items(),
                key=lambda item: (item[0].value if isinstance(
                    item[0], StageId) else str(item[0])),
            )
        },
        "payload": payload_digest,
    }
    digest = _sha256(canonical_json(payload))
    logger.debug("input_hash(%s) = %s", stage_id, digest)
    return digest


__all__ = ["canonical_json", "compute_input_hash", "compute_params_hash"]
