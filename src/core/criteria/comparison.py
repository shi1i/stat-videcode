"""Сравнение законов (S10): таблица результатов и правило выбора лучшего."""

from __future__ import annotations

import logging
from typing import Iterable, Sequence

from core.domain.criteria import ComparisonRow, ComparisonTable, CriteriaResult
from core.enums import Decision, DistributionId, SelectionRule

logger = logging.getLogger(__name__)

_DEFAULT_ALPHA = 0.05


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


def _maxp_key(row: ComparisonRow) -> tuple[float, float]:
    """Ключ сортировки для правила «максимум p-value».

    Args:
        row: строка сравнения.

    Returns:
        tuple[float, float]: (p-value, −статистика) — больше значит лучше.
    """
    p_value = row.best_p_value if row.best_p_value is not None else -1.0
    statistic = row.min_statistic if row.min_statistic is not None else float(
        "inf")
    return (p_value, -statistic)


def _minstat_key(row: ComparisonRow) -> tuple[float, float]:
    """Ключ сортировки для правила «минимум статистики».

    Args:
        row: строка сравнения.

    Returns:
        tuple[float, float]: (статистика, −p-value) — меньше значит лучше.
    """
    statistic = row.min_statistic if row.min_statistic is not None else float(
        "inf")
    p_value = row.best_p_value if row.best_p_value is not None else -1.0
    return (statistic, -p_value)


def _rank_key(row: ComparisonRow) -> tuple[bool, float, float, str]:
    """Ключ ранжирования строк таблицы.

    Args:
        row: строка сравнения.

    Returns:
        tuple[bool, float, float, str]: неприменимые — в конец, далее по p-value и статистике.
    """
    p_value = row.best_p_value if row.best_p_value is not None else -1.0
    statistic = row.min_statistic if row.min_statistic is not None else float(
        "inf")
    return (not row.applicable, -p_value, statistic, row.distribution.value)


def build_table(
    results: dict[DistributionId,
                  Sequence[CriteriaResult]]) -> ComparisonTable:
    """Строит таблицу сравнения законов по результатам критериев.

    Args:
        results: результаты критериев по каждому закону (выход S9).

    Returns:
        ComparisonTable: строки с рангом, лучший p-value/статистика и сводные предупреждения.
    """
    alpha = _DEFAULT_ALPHA
    for criterion_results in results.values():
        for item in criterion_results:
            if item.alpha is not None:
                alpha = item.alpha
                break

    rows: list[ComparisonRow] = []
    for dist_id, criterion_results in results.items():
        applicable_items = [
            item for item in criterion_results if item.applicable
        ]
        p_values = [
            item.p_value for item in applicable_items
            if item.p_value is not None
        ]
        statistics = [
            item.statistic for item in applicable_items
            if item.statistic is not None
        ]
        decisions = [item.decision for item in applicable_items]

        if any(decision is Decision.ACCEPT for decision in decisions):
            decision = Decision.ACCEPT
        elif applicable_items:
            decision = Decision.REJECT
        else:
            decision = Decision.NOT_APPLICABLE

        warnings_list = _dedupe(warning for item in criterion_results
                                for warning in item.warnings)
        payload = {
            "distribution": dist_id,
            "results": list(criterion_results),
            "applicable": bool(applicable_items),
            "best_p_value": max(p_values) if p_values else None,
            "min_statistic": min(statistics) if statistics else None,
            "decision": decision,
            "rank": None,
            "warnings": warnings_list,
        }
        rows.append(ComparisonRow(**payload))
        # TODO(contract): ComparisonRow.min_statistic объявлен с ge=0, а статистика
        # Романовского знакопеременна — строка собирается через model_construct.
        rows.append(ComparisonRow.model_construct(**payload))

    rows.sort(key=_rank_key)
    rank = 0
    ranked: list[ComparisonRow] = []
    for row in rows:
        if row.applicable:
            rank += 1
            ranked.append(row.model_copy(update={"rank": rank}))
        else:
            ranked.append(row.model_copy(update={"rank": None}))

    logger.debug("таблица сравнения: %d законов, применимых %d", len(ranked),
                 rank)
    return ComparisonTable(rows=ranked,
                           rule=SelectionRule.MAX_PVALUE,
                           best=None,
                           alpha=alpha)


def select_best(
    table: ComparisonTable,
    rule: SelectionRule = SelectionRule.MAX_PVALUE,
) -> DistributionId | None:
    """Выбирает лучший закон по правилу.

    Args:
        table: таблица сравнения.
        rule: правило выбора: ``MAX_PVALUE`` (по умолчанию), ``MIN_STATISTIC``, ``MANUAL``.

    Returns:
        DistributionId | None: выбранный закон либо ``None``, если выбрать не из чего.
    """
    if rule is SelectionRule.MANUAL:
        # TODO(contract): в §2.26 поле названо winner, в §4.8 у ComparisonTable — best.
        # Используем существующее поле best.
        return table.best

    rows = [row for row in table.applicable_rows]
    if not rows:
        return None

    if rule is SelectionRule.MAX_PVALUE:
        candidates = [row for row in rows if row.best_p_value is not None]
        if candidates:
            return max(candidates, key=_maxp_key).distribution
        fallback = [row for row in rows if row.min_statistic is not None]
        if fallback:
            return min(fallback, key=_minstat_key).distribution
        return None

    if rule is SelectionRule.MIN_STATISTIC:
        candidates = [row for row in rows if row.min_statistic is not None]
        if candidates:
            return min(candidates, key=_minstat_key).distribution
        return None

    return None


__all__ = ["SelectionRule", "build_table", "select_best"]
