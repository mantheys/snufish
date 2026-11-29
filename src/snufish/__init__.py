"""SNUfish: community benchmarks of solar neutrino tools.

Inline use: :func:`rate` and :func:`cross_section` (:mod:`snufish.api`); the full engine is
:mod:`snufish.engine`.
"""

__version__ = "0.5.0"

from .api import NightUnavailableError, Rate, cross_section, rate  # noqa: E402

__all__ = ["NightUnavailableError", "Rate", "__version__", "cross_section", "rate"]
