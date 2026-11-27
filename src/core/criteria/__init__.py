"""Слой критериев согласия: Пирсона, Колмогорова, Романовского, Ястремского + сравнение."""

from __future__ import annotations

from core.criteria.comparison import SelectionRule, build_table, select_best
from core.criteria.engine import applicability, evaluate_family
from core.criteria.kolmogorov import run_kolmogorov
from core.criteria.pearson import run_pearson
from core.criteria.romanovsky import run_romanovsky
from core.criteria.yastremsky import run_yastremsky

__all__ = [
    "SelectionRule",
    "applicability",
    "build_table",
    "evaluate_family",
    "run_kolmogorov",
    "run_pearson",
    "run_romanovsky",
    "run_yastremsky",
    "select_best",
]
