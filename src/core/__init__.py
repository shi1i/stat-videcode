# core/__init__.py
"""Headless-ядро статистического анализа эмпирических данных (без UI)."""

__version__ = "0.1.0"

from core.domain import __all__ as domain
from core.enums import __all__ as enums
from core.criteria import __all__ as criteria
from core.distributions import __all__ as distributions
from core.errors import __all__ as errors
from core.io import __all__ as io
from core.pipeline import __all__ as pipeline
from core.report import __all__ as report

__all__ = [
    __version__,
    *domain,
    *enums,
    *criteria,
    *distributions,
    *errors,
    *io,
    *pipeline,
    *report
]