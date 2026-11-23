"""Grids of scenarios for comparing outcomes, UI-free.

Each grid varies some `Config` fields and takes the rest from a base
scenario. The result is a table with one row per scenario.
"""

import math
from collections.abc import Sequence
from enum import StrEnum
from itertools import product

import numpy as np
import pandas as pd

from .config import Config
from .scenario import calc_results

# Realkredit loans for owner-occupied homes may not exceed 80 % of the
# price; above that, buyers need a bank loan, which is not modeled.
MAX_LOAN_TO_VALUE_RATIO = 0.8


class Status(StrEnum):
    """Whether a scenario's final net worth is usable."""

    OK = "ok"
    # The monthly funds go negative; the final value is rough.
    SHORTFALL = "shortfall"
    # The cash does not cover the down payment and fees.
    UNAFFORDABLE = "unaffordable"
    # The loan is above the realkredit limit for the price.
    ABOVE_LTV_LIMIT = "above_ltv_limit"


def final_outcome(cfg: Config) -> tuple[float, Status]:
    """The final net worth (NaN if the purchase is not possible)."""
    max_loan = MAX_LOAN_TO_VALUE_RATIO * cfg.home_price
    if cfg.loan_amount > max_loan and not math.isclose(
        cfg.loan_amount, max_loan
    ):
        return np.nan, Status.ABOVE_LTV_LIMIT
    results = calc_results(cfg)
    if results is None:
        return np.nan, Status.UNAFFORDABLE
    if results.first_shortfall_month is not None:
        return results.final_net_worth, Status.SHORTFALL
    return results.final_net_worth, Status.OK


def price_appreciation_grid(
    base: Config,
    home_prices: Sequence[float],
    appreciation_rates: Sequence[float],
) -> pd.DataFrame:
    """Final net worth per home price and appreciation rate.

    The loan stays at `base.loan_amount`: it is set by the household's
    finances, not by the price. Returns one row per combination, with
    the columns home_price, home_appreciation_rate, final_net_worth and
    status.
    """
    base_fields = base.model_dump()
    rows = []
    for price, rate in product(home_prices, appreciation_rates):
        # model_validate, not model_copy: model_copy skips validation.
        cfg = Config.model_validate(
            base_fields | {"home_price": price, "home_appreciation_rate": rate}
        )
        value, status = final_outcome(cfg)
        rows.append(
            {
                "home_price": price,
                "home_appreciation_rate": rate,
                "final_net_worth": value,
                "status": status,
            }
        )
    return pd.DataFrame(rows)
