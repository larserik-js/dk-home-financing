import numpy as np
import pytest

from dk_home_financing.config import Config
from dk_home_financing.scenario import calc_results
from dk_home_financing.sweep import (
    Status,
    final_outcome,
    price_appreciation_grid,
)


def test_final_outcome_of_an_ok_scenario_is_its_final_net_worth() -> None:
    cfg = Config()
    results = calc_results(cfg)
    assert results is not None
    value, status = final_outcome(cfg)
    assert status == Status.OK
    assert value == pytest.approx(results.final_net_worth)


def test_a_loan_above_80_percent_of_the_price_is_not_possible() -> None:
    value, status = final_outcome(
        Config(home_price=6e6, loan_amount=5e6, init_cash=2e6)
    )
    assert status == Status.ABOVE_LTV_LIMIT
    assert np.isnan(value)


def test_a_loan_of_exactly_80_percent_of_the_price_is_possible() -> None:
    _, status = final_outcome(Config(home_price=5e6, loan_amount=4e6))
    assert status == Status.OK


def test_a_purchase_the_cash_does_not_cover_is_unaffordable() -> None:
    value, status = final_outcome(Config(home_price=13e6, loan_amount=5e6))
    assert status == Status.UNAFFORDABLE
    assert np.isnan(value)


def test_a_shortfall_keeps_its_rough_value() -> None:
    value, status = final_outcome(Config(init_net_monthly_income=25_000))
    assert status == Status.SHORTFALL
    assert np.isfinite(value)


def test_grid_has_one_row_per_combination() -> None:
    prices = [8e6, 10e6]
    rates = [0.03, 0.05, 0.07]
    df = price_appreciation_grid(Config(), prices, rates)
    assert list(df.columns) == [
        "home_price",
        "home_appreciation_rate",
        "final_net_worth",
        "status",
    ]
    pairs = list(zip(df["home_price"], df["home_appreciation_rate"]))
    assert pairs == [(p, r) for p in prices for r in rates]


def test_grid_keeps_the_base_loan_and_other_fields() -> None:
    base = Config(loan_amount=4e6, financial_return_rate=0.05)
    df = price_appreciation_grid(base, [9e6], [0.04])
    expected, _ = final_outcome(
        Config(
            loan_amount=4e6,
            financial_return_rate=0.05,
            home_price=9e6,
            home_appreciation_rate=0.04,
        )
    )
    assert df["final_net_worth"].iloc[0] == pytest.approx(expected)


def test_grid_marks_cells_the_household_cannot_buy() -> None:
    # Loan 5M: 6M is above the 80 % limit, 13M is beyond the 5.1M cash.
    df = price_appreciation_grid(Config(), [6e6, 10e6, 13e6], [0.05])
    assert list(df["status"]) == [
        Status.ABOVE_LTV_LIMIT,
        Status.OK,
        Status.UNAFFORDABLE,
    ]


def test_grid_rejects_invalid_values() -> None:
    with pytest.raises(ValueError):
        price_appreciation_grid(Config(), [0.0], [0.05])
