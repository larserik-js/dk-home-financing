"""Danish home financing: a realkredit loan, the home, and investing
what is left each month.

Run a scenario with `calc_results(Config(...))` and draw it with `plot`.
"""

from .config import Config
from .plotting import plot
from .scenario import Results, calc_results

__all__ = ["Config", "Results", "calc_results", "plot"]
