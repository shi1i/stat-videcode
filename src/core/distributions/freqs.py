"""Ожидаемые частоты ``n·p`` и объединение редких интервалов (S8).

``merge_rare_intervals`` — единственная ручная процедура группировки (в scipy её нет).
"""

from __future__ import annotations

import logging
from typing import Sequence

from core.domain.distributions import MergedBins, TheoreticalFreqs, TheoreticalProbs
from core.enums import TailMerging

logger = logging.getLogger(__name__)


def _merge_target(index: int, expected: list[float], rule: TailMerging) -> int:
    """Выбирает соседа, с которым сливается редкий интервал.

    Args:
        index: индекс редкого интервала.
        expected: текущие ожидаемые частоты.
        rule: правило объединения.

    Returns:
        int: индекс соседа для слияния.
    """
    last = len(expected) - 1
    if rule is TailMerging.BOTH_TAILS:
        if index == 0:
            return 1
        if index == last:
            return last - 1
    if index == 0:
        return 1
    if index == last:
        return last - 1
    left, right = expected[index - 1], expected[index + 1]
    return index - 1 if left <= right else index + 1


def merge_rare_intervals(
    observed: Sequence[int],
    expected: Sequence[float],
    *,
    min_expected: float = 5.0,
    rule: TailMerging = TailMerging.TO_NEIGHBOUR,
) -> MergedBins:
    """Объединяет интервалы с ``expected < min_expected`` с соседями.

    Единственная ручная группировка ядра: пока есть редкий интервал и групп больше
    одной, самый редкий интервал сливается с соседом (по правилу ``rule``).

    Args:
        observed: наблюдаемые частоты по интервалам.
        expected: ожидаемые частоты ``n·p`` по интервалам.
        min_expected: порог, ниже которого интервал считается редким.
        rule: правило объединения (``TO_NEIGHBOUR`` — с более редким соседом,
            ``BOTH_TAILS`` — сначала свести хвосты, ``NONE`` — не объединять).

    Returns:
        MergedBins: частоты после объединения, карта групп и число групп.

    Raises:
        ValueError: если длины ``observed`` и ``expected`` не совпадают.
    """
    obs = [int(value) for value in observed]
    exp = [float(value) for value in expected]
    if len(obs) != len(exp):
        raise ValueError("длины observed и expected должны совпадать")

    groups = [[index] for index in range(len(exp))]
    if rule is TailMerging.NONE or len(exp) < 2:
        return MergedBins(observed=obs,
                          expected=exp,
                          group_map=groups,
                          n_groups=len(exp),
                          merged=False)

    merged = False
    while len(exp) > 1:
        rare = [
            index for index, value in enumerate(exp) if value < min_expected
        ]
        if not rare:
            break
        source = min(rare, key=lambda index: exp[index])
        target = _merge_target(source, exp, rule)
        low, high = min(source, target), max(source, target)
        exp[low] += exp[high]
        obs[low] += obs[high]
        groups[low] += groups[high]
        del exp[high], obs[high], groups[high]
        merged = True

    logger.debug("объединение редких интервалов: %d → %d групп", len(expected),
                 len(exp))
    return MergedBins(observed=obs,
                      expected=exp,
                      group_map=groups,
                      n_groups=len(exp),
                      merged=merged)


def _group_edges(edges: Sequence[float],
                 groups: Sequence[Sequence[int]]) -> list[float]:
    """Строит границы интервалов после объединения групп.

    Args:
        edges: исходные границы интервалов.
        groups: карта групп (индексы исходных интервалов).

    Returns:
        list[float]: границы объединённых интервалов.
    """
    if not edges or not groups:
        return []
    result = [float(edges[groups[0][0]])]
    for group in groups:
        last_source = group[-1] + 1
        if last_source >= len(edges):
            logger.debug("карта групп выходит за границы bin_edges: %s",
                         groups)
            break
        result.append(float(edges[last_source]))
    return result


def expected_freqs(
    probs: TheoreticalProbs,
    observed: Sequence[int],
    n: int,
    *,
    min_expected: float,
    rule: TailMerging,
) -> TheoreticalFreqs:
    """Считает ожидаемые частоты ``n·p`` и объединяет редкие интервалы.

    Args:
        probs: теоретические вероятности интервалов (S7).
        observed: наблюдаемые частоты, согласованные с ``probs.probs``.
        n: объём выборки.
        min_expected: порог объединения редких интервалов.
        rule: правило объединения.

    Returns:
        TheoreticalFreqs: наблюдаемые и ожидаемые частоты после объединения.

    Raises:
        ValueError: если длины ``observed`` и ``probs.probs`` не совпадают.
    """
    if len(observed) != len(probs.probs):
        raise ValueError(
            f"длины observed ({len(observed)}) и probs ({len(probs.probs)}) должны совпадать"
        )

    expected = [float(probability) * float(n) for probability in probs.probs]
    merged = merge_rare_intervals(observed,
                                  expected,
                                  min_expected=min_expected,
                                  rule=rule)
    edges = _group_edges(probs.bin_edges, merged.group_map)

    return TheoreticalFreqs(
        distribution=probs.distribution,
        bin_edges=edges,
        observed=list(merged.observed),
        expected=list(merged.expected),
        n=int(n),
        groups=[list(group) for group in merged.group_map],
        n_groups=merged.n_groups,
        min_expected=float(min_expected),
    )


__all__ = ["expected_freqs", "merge_rare_intervals"]
