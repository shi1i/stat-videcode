from typing import Any, Sequence

from ttt.core.domain.criteria import ComparisonTable
from ttt.core.domain.report import Report


def render_markdown(report: Report) -> str:
    """Контекст, гистограмма/ЭФР, кандидаты, параметры, критерии, выбранный закон, обоснование."""


def table_md(rows: Sequence[Sequence[Any]], header: Sequence[str]) -> str:
    ...


def render_criteria_table(table: ComparisonTable) -> str:
    ...
