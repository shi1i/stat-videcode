from __future__ import annotations

from dataclasses import dataclass
from typing import Union

from core.domain.session import SessionState


@dataclass(frozen=True, slots=True)
class Progress:
    stage: int
    total: int
    title: str


@dataclass(frozen=True, slots=True)
class Success:
    result: SessionState


@dataclass(frozen=True, slots=True)
class Failure:
    message: str


@dataclass(frozen=True, slots=True)
class ExportResult:
    message: str
    error: bool = False


Message = Union[Progress, Success, Failure, ExportResult]
