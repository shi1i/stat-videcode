from typing import Sequence

from ttt.core.domain.distributions import TheoreticalFreqs, TheoreticalProbs
from ttt.core.enums import TailMerging


def expected_freqs(probs: TheoreticalProbs, observed: Sequence[int], n: int, *,
                   min_expected: float, rule: TailMerging) -> TheoreticalFreqs:
    ...


def merge_rare_intervals(
        observed: Sequence[int],
        expected: Sequence[float],
        *,
        min_expected: float = 5.0,
        rule: TailMerging = TailMerging.TO_NEIGHBOUR) -> MergedBins:
    """Объединение интервалов с n·p < min_expected (единственная ручная группировка)."""
