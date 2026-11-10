from pathlib import Path
from typing import Any

from ttt.core.domain.session import SessionState


def to_jsonable(obj: Any) -> Any:
    """numpy/pydantic/enum/datetime → JSON-нативные типы."""


def dump_session(state: SessionState) -> str:
    ...


def load_session(raw: str) -> SessionState:
    ...


def save_session(state: SessionState, path: str | Path) -> Path:
    ...


def read_session(path: str | Path) -> SessionState:
    ...
