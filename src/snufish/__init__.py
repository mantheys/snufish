"""SNUfish: community benchmarks of solar neutrino tools.

Inline use: :func:`rate`, :func:`spectrum` and :func:`cross_section` (:mod:`snufish.api`); the full engine is
:mod:`snufish.engine`.
"""

__version__ = "0.5.0"

from .api import NightUnavailableError, Rate, Spectrum, cross_section, rate, spectrum  # noqa: E402

__all__ = ["NightUnavailableError", "Rate", "Spectrum", "__version__", "cross_section", "rate", "spectrum"]
