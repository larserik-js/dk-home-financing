"""Grids of scenarios for comparing outcomes, UI-free.

Each grid varies some `Config` fields and takes the rest from a base
scenario. The result is a table with one row per scenario.

Each scenario is validated like any `Config`: a value outside its field's
range raises `pydantic.ValidationError`.
"""

import math
from collections.abc import Iterable
from enum import StrEnum
from itertools import product

import numpy as np
import pandas as pd

from .config import MAX_LOAN_TO_VALUE_RATIO, Config, exceeds_loan_limit
from .scenario import Results, calc_results


class Status(StrEnum):
    """Whether a scenario's final net worth is usable."""

    OK = "ok"
    # The monthly funds go negative; the final value is rough.
    SHORTFALL = "shortfall"
    # The cash does not cover the down payment and fees.
    UNAFFORDABLE = "unaffordable"
    # The loan is above the realkredit limit for the price.
    ABOVE_LTV_LIMIT = "above_ltv_limit"


def _outcome(cfg: Config) -> tuple[Results | None, Status]:
    """The scenario's results (None if the cash does not cover it)."""
    results = calc_results(cfg)
    if results is None:
        return None, Status.UNAFFORDABLE
    if results.first_shortfall_month is not None:
        return results, Status.SHORTFALL
    return results, Status.OK


def final_outcome(cfg: Config) -> tuple[float, Status]:
    """The final net worth (NaN if the cash does not cover the purchase)."""
    results, status = _outcome(cfg)
    if results is None:
        return np.nan, status
    return results.final_net_worth, status


def _grid_outcome(
    base: Config, cell: dict[str, float]
) -> tuple[float, Status]:
    """`final_outcome` of `base` with the cell's fields, if it can exist.

    `Config` rejects a loan above the limit, so the cell's other fields
    are validated without the loan first.
    """
    # model_validate, not model_copy: model_copy skips validation.
    fields = base.model_dump() | cell
    no_loan = Config.model_validate(fields | {"loan_amount": 0.0})
    if exceeds_loan_limit(base.loan_amount, no_loan.home_price):
        return np.nan, Status.ABOVE_LTV_LIMIT
    return final_outcome(Config.model_validate(fields))


def price_appreciation_grid(
    base: Config,
    home_prices: Iterable[float],
    appreciation_rates: Iterable[float],
) -> pd.DataFrame:
    """Final net worth per home price and appreciation rate.

    The loan stays at `base.loan_amount`: it is set by the household's
    finances, not by the price. Returns one row per combination, with
    the columns home_price, home_appreciation_rate, final_net_worth and
    status. The rows follow the given order of the prices and, within
    each price, of the rates.

    A price for which the loan is above the realkredit limit gives NaN
    and ABOVE_LTV_LIMIT, also when the cash would not cover the purchase.
    """
    rows = []
    for price, rate in product(home_prices, appreciation_rates):
        cell = {"home_price": price, "home_appreciation_rate": rate}
        value, status = _grid_outcome(base, cell)
        rows.append(
            {
                "home_price": price,
                "home_appreciation_rate": rate,
                "final_net_worth": value,
                "status": status,
            }
        )
    # The columns are named so that an empty grid keeps them.
    columns = [
        "home_price",
        "home_appreciation_rate",
        "final_net_worth",
        "status",
    ]
    return pd.DataFrame(rows, columns=columns)


def max_loan_to_value_ratio(home_price: float, max_loan: float) -> float:
    """The highest ratio the household can choose for the home.

    `max_loan` is the most the household can borrow; the realkredit limit
    caps the ratio further.
    """
    return min(MAX_LOAN_TO_VALUE_RATIO, max_loan / home_price)


def loan_to_value_curve(
    base: Config, max_loan: float, step: float = 0.01
) -> pd.DataFrame:
    """Final net worth per loan-to-value ratio for the base scenario.

    The ratios are the multiples of `step` from 0 up to
    `max_loan_to_value_ratio`, plus that maximum itself (the household's
    full loan, `max_loan`, unless the realkredit limit is lower). The loan
    is the ratio times the home price and replaces `base.loan_amount`,
    which plays no part. `step` must be positive. Returns one row per
    ratio, in increasing order, with the columns loan_to_value_ratio,
    loan_amount, final_net_worth, status, down_payment and
    first_monthly_payment. The net worth and both payments are NaN if the
    cash does not cover the purchase.
    """
    base_fields = base.model_dump()
    max_ratio = max_loan_to_value_ratio(base.home_price, max_loan)
    ratios = np.arange(math.floor(max_ratio / step) + 1) * step
    if not math.isclose(ratios[-1], max_ratio):
        ratios = np.append(ratios, max_ratio)
    rows = []
    for ratio in ratios:
        loan = float(ratio) * base.home_price
        cfg = Config.model_validate(base_fields | {"loan_amount": loan})
        results, status = _outcome(cfg)
        row = {
            "loan_to_value_ratio": float(ratio),
            "loan_amount": loan,
            "final_net_worth": np.nan,
            "status": status,
            "down_payment": np.nan,
            "first_monthly_payment": np.nan,
        }
        if results is not None:
            row["final_net_worth"] = results.final_net_worth
            row["down_payment"] = results.realkredit_loan.down_payment
            row["first_monthly_payment"] = results.first_monthly_payment
        rows.append(row)
    return pd.DataFrame(rows)


def best_ratio_grid(
    base: Config,
    home_prices: Iterable[float],
    appreciation_rates: Iterable[float],
    max_loan: float,
    step: float = 0.01,
) -> pd.DataFrame:
    """The best loan-to-value ratio per home price and appreciation rate.

    Each cell runs `loan_to_value_curve` with `max_loan`, the most the
    household can borrow, and picks the ratio with the highest final net
    worth among the OK scenarios (shortfall values are too rough to
    compare); `base.loan_amount` plays no part. Returns one row per
    combination, with the columns home_price, home_appreciation_rate,
    best_loan_to_value_ratio, final_net_worth and status: OK if a ratio
    was found; otherwise NaN, with SHORTFALL if some ratio is affordable,
    else UNAFFORDABLE. The rows are ordered as in
    `price_appreciation_grid`.
    """
    # The curve sets the loans.
    base_fields = base.model_dump() | {"loan_amount": 0.0}
    rows = []
    for price, rate in product(home_prices, appreciation_rates):
        cfg = Config.model_validate(
            base_fields | {"home_price": price, "home_appreciation_rate": rate}
        )
        curve = loan_to_value_curve(cfg, max_loan, step)
        ok = curve[curve["status"] == Status.OK]
        if not ok.empty:
            best = ok.loc[ok["final_net_worth"].idxmax()]
            ratio = float(best["loan_to_value_ratio"])
            value = float(best["final_net_worth"])
            status = Status.OK
        else:
            ratio, value = np.nan, np.nan
            affordable = (curve["status"] == Status.SHORTFALL).any()
            status = Status.SHORTFALL if affordable else Status.UNAFFORDABLE
        rows.append(
            {
                "home_price": price,
                "home_appreciation_rate": rate,
                "best_loan_to_value_ratio": ratio,
                "final_net_worth": value,
                "status": status,
            }
        )
    # The columns are named so that an empty grid keeps them.
    columns = [
        "home_price",
        "home_appreciation_rate",
        "best_loan_to_value_ratio",
        "final_net_worth",
        "status",
    ]
    return pd.DataFrame(rows, columns=columns)
