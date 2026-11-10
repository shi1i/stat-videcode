from pathlib import Path

from ttt.core.domain.session import SessionState
from ttt.core.enums import ReportFormat


def export(state: SessionState,
           path: str | Path,
           fmt: ReportFormat | str = "json") -> Path:
    ...
