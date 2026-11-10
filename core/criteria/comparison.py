from enum import StrEnum

from ttt.core.domain.criteria import ComparisonTable, CriteriaResult
from ttt.core.enums import DistributionId


class SelectionRule(StrEnum):
    MAX_PVALUE = "max_pvalue"
    MIN_STATISTIC = "min_statistic"
    MANUAL = "manual"


def build_table(
        results: dict[DistributionId,
                      list[CriteriaResult]]) -> ComparisonTable:
    ...


def select_best(
        table: ComparisonTable,
        rule: SelectionRule = SelectionRule.MAX_PVALUE
) -> DistributionId | None:
    """max p-value среди применимых, tie-break по min статистике."""
