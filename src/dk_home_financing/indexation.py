"""Projection of amounts into future years.

Assumption: an indexed amount grows by one constant effective annual
rate, compounded yearly from year 0. Year 0 is the first simulated year,
not a calendar year. Real indexation rules (adjustment intervals, lags,
rounding) are not modeled; each caller chooses and documents the rate
that stands in for the index its amount follows.
"""

import numpy as np

from .typing_aliases import FloatArray


def index_amounts(
    base_amount: float, growth_rate: float, n_years: int
) -> FloatArray:
    """Return the amount in force during each year 0 to n_years - 1.

    The result is an array of length n_years. n_years must be at least 0
    and growth_rate above -1 (-100 %); otherwise raises ValueError.
    """
    if n_years < 0:
        raise ValueError("n_years must be at least 0")
    if growth_rate <= -1.0:
        raise ValueError("growth_rate must be above -1")
    growth_factors = np.power(
        1.0 + growth_rate, np.arange(n_years), dtype=np.float64
    )
    return base_amount * growth_factors
