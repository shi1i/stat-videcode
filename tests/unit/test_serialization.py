"""Сериализация: to_jsonable, снимки сессии, версия схемы."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pytest

from core.domain.config import Config
from core.domain.session import SessionState
from core.enums import StageId
from core.errors import SerializationError
from core.io.serialization import (
    dump_session,
    load_session,
    read_session,
    save_session,
    to_jsonable,
)


def test_to_jsonable_converts_numpy_enum_datetime() -> None:
    """numpy/enum/datetime приводятся к JSON-нативным типам."""
    payload = {
        "int": np.int64(3),
        "float": np.float64(1.5),
        "array": np.array([1, 2, 3]),
        "enum": StageId.S4,
        "date": datetime(2024, 5, 1, tzinfo=timezone.utc),
    }

    converted = to_jsonable(payload)

    assert converted["int"] == 3
    assert converted["float"] == 1.5
    assert converted["array"] == [1.0, 2.0, 3.0]
    assert converted["enum"] == "S4"
    assert converted["date"].startswith("2024-05-01")
    assert json.dumps(converted) is not None


def test_to_jsonable_rejects_unknown_type() -> None:
    """Неподдерживаемый тип — TypeError."""
    with pytest.raises(TypeError):
        to_jsonable(object())


def test_dump_load_session_round_trip() -> None:
    """dump_session/load_session сохраняют состояние без потерь."""
    state = SessionState(config=Config())
    state.stage_params[StageId.S0] = {"seed": 42}

    restored = load_session(dump_session(state))

    assert restored.model_dump() == state.model_dump()
    assert restored.session_id == state.session_id


def test_save_read_session_via_tmp_path(tmp_path: Path) -> None:
    """save_session/read_session работают с диском."""
    state = SessionState(config=Config(title="Проверка"))
    path = tmp_path / "session.json"

    written = save_session(state, path)

    assert written == path
    assert read_session(path).config.title == "Проверка"


def test_schema_version_mismatch_raises() -> None:
    """Неподдерживаемая schema_version отклоняется."""
    state = SessionState(config=Config())
    payload = json.loads(state.model_dump_json())
    payload["schema_version"] = 2

    with pytest.raises(ValueError):
        SessionState.from_json(json.dumps(payload))


def test_load_session_wraps_errors() -> None:
    """Битый JSON превращается в SerializationError."""
    with pytest.raises(SerializationError):
        load_session("{not json")
