"""Слой распределений: обёртки над ``scipy.stats`` (8 законов, подгонка, CDF, вероятности, частоты)."""

from __future__ import annotations

from core.distributions.cdf import step_cdf, theoretical_cdf
from core.distributions.families import (
    FAMILIES,
    families_of,
    family_warnings,
    get_family,
    scipy_dist,
)
from core.distributions.fitting import fit_all, fit_family, fit_warnings
from core.distributions.freqs import expected_freqs, merge_rare_intervals
from core.distributions.heuristics import score_candidate, suggest_candidates
from core.distributions.probs import discrete_probs, interval_probs

__all__ = [
    "FAMILIES",
    "discrete_probs",
    "expected_freqs",
    "families_of",
    "family_warnings",
    "fit_all",
    "fit_family",
    "fit_warnings",
    "get_family",
    "interval_probs",
    "merge_rare_intervals",
    "score_candidate",
    "scipy_dist",
    "step_cdf",
    "suggest_candidates",
    "theoretical_cdf",
]
