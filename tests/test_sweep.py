import numpy as np
import pandas as pd
import pytest
from pydantic import ValidationError

from dk_home_financing.config import MAX_LOAN_TO_VALUE_RATIO, Config
from dk_home_financing.scenario import Results, calc_results
from dk_home_financing.sweep import (
    Status,
    best_ratio_grid,
    final_outcome,
    loan_to_value_curve,
    max_loan_to_value_ratio,
    price_appreciation_grid,
)

# Defaults: home price 10M, loan 5M (loan-to-value ratio 0.5), initial
# cash 5.1M, net income 50,000 and living expenses 20,000 a month, home
# appreciation 7 %, 30 years. The down payment is the price minus the
# loan, so with 5.1M of cash a 5M loan buys at most about a 10M home.
# The most the household can borrow (`max_loan`) is not a Config field; the
# tests of the ratios pass it explicitly.

GRID_COLUMNS = [
    "home_price",
    "home_appreciation_rate",
    "final_net_worth",
    "status",
]
BEST_RATIO_COLUMNS = [
    "home_price",
    "home_appreciation_rate",
    "best_loan_to_value_ratio",
    "final_net_worth",
    "status",
]
CURVE_COLUMNS = [
    "loan_to_value_ratio",
    "loan_amount",
    "final_net_worth",
    "status",
    "down_payment",
    "first_monthly_payment",
]


def _results(cfg: Config) -> Results:
    results = calc_results(cfg)
    assert results is not None
    return results


# --- final_outcome --------------------------------------------------------------


def test_final_outcome_of_an_ok_scenario_is_its_final_net_worth() -> None:
    cfg = Config()
    value, status = final_outcome(cfg)
    assert status == Status.OK
    # The value is defined as the scenario's final net worth.
    assert value == pytest.approx(_results(cfg).final_net_worth)


def test_a_loan_of_exactly_80_percent_of_the_price_is_possible() -> None:
    # 4M / 5M = 80 %: "may not exceed" allows the limit itself.
    _, status = final_outcome(Config(home_price=5e6, loan_amount=4e6))
    assert status == Status.OK


def test_a_purchase_the_cash_does_not_cover_is_unaffordable() -> None:
    # Down payment 13M - 5M = 8M, above the 5.1M of cash.
    value, status = final_outcome(Config(home_price=13e6, loan_amount=5e6))
    assert status == Status.UNAFFORDABLE
    assert np.isnan(value)


def test_a_shortfall_keeps_its_rough_final_net_worth() -> None:
    # 25,000 of income minus 20,000 of expenses cannot pay a 5M loan's
    # monthly payment (about 24,000 at 4 % over 30 years).
    cfg = Config(init_net_monthly_income=25_000)
    value, status = final_outcome(cfg)
    assert status == Status.SHORTFALL
    # The purchase is possible, so the value is the scenario's (rough)
    # final net worth, not NaN.
    assert value == pytest.approx(_results(cfg).final_net_worth)


# --- price_appreciation_grid ----------------------------------------------------


def test_grid_has_the_stated_columns() -> None:
    df = price_appreciation_grid(Config(), [10e6], [0.05])
    assert list(df.columns) == GRID_COLUMNS


def test_grid_rows_follow_the_given_prices_then_the_given_rates() -> None:
    # Unsorted inputs: the rows keep the given order.
    df = price_appreciation_grid(Config(), [10e6, 8e6], [0.05, 0.03, 0.07])
    np.testing.assert_allclose(
        df[["home_price", "home_appreciation_rate"]],
        [
            (10e6, 0.05),
            (10e6, 0.03),
            (10e6, 0.07),
            (8e6, 0.05),
            (8e6, 0.03),
            (8e6, 0.07),
        ],
    )


def test_grid_of_no_prices_is_an_empty_table_with_the_columns() -> None:
    df = price_appreciation_grid(Config(), [], [0.05])
    assert len(df) == 0
    assert list(df.columns) == GRID_COLUMNS


def test_grid_keeps_the_base_loan_and_other_fields() -> None:
    base = Config(loan_amount=4e6, financial_return_rate=0.05)
    df = price_appreciation_grid(base, [9e6], [0.04])
    # The cell is the base scenario with the cell's price and rate.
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
    # Loan 5M: at 6M it is above 80 % of the price; at 10M it is 50 % and
    # the 5M down payment fits the 5.1M of cash; at 13M the 8M down
    # payment does not.
    df = price_appreciation_grid(Config(), [6e6, 10e6, 13e6], [0.05])
    statuses = dict(zip(df["home_price"], df["status"]))
    assert statuses == {
        6e6: Status.ABOVE_LTV_LIMIT,
        10e6: Status.OK,
        13e6: Status.UNAFFORDABLE,
    }


def test_grid_checks_the_realkredit_limit_before_the_cash() -> None:
    # 5M / 6M = 83 %, and 0.5M of cash does not cover the 1M down payment:
    # both stop the purchase, and the limit is reported.
    df = price_appreciation_grid(Config(init_cash=0.5e6), [6e6], [0.05])
    assert df["status"].iloc[0] == Status.ABOVE_LTV_LIMIT
    assert np.isnan(df["final_net_worth"].iloc[0])


def test_grid_rejects_an_invalid_rate_also_above_the_realkredit_limit() -> (
    None
):
    # Config: the appreciation rate must be above -100 %. The 5M loan is
    # 83 % of 6M, which on its own would only mark the cell.
    with pytest.raises(ValidationError):
        price_appreciation_grid(Config(), [6e6], [-1.0])


def test_grid_rejects_a_value_out_of_its_fields_range() -> None:
    # Config: the home price must be above 0.
    with pytest.raises(ValidationError):
        price_appreciation_grid(Config(), [0.0], [0.05])


# --- max_loan_to_value_ratio ----------------------------------------------------


def test_max_ratio_is_the_household_loan_over_the_price() -> None:
    ratio = max_loan_to_value_ratio(home_price=10e6, max_loan=5e6)
    assert ratio == pytest.approx(0.5)


def test_max_ratio_is_capped_at_the_realkredit_limit() -> None:
    # 5M / 5M = 100 %, capped at 80 %.
    ratio = max_loan_to_value_ratio(home_price=5e6, max_loan=5e6)
    assert ratio == pytest.approx(MAX_LOAN_TO_VALUE_RATIO)


# --- loan_to_value_curve --------------------------------------------------------


def test_curve_has_the_stated_columns() -> None:
    curve = loan_to_value_curve(Config(), max_loan=5e6, step=0.25)
    assert list(curve.columns) == CURVE_COLUMNS


def test_curve_steps_the_ratios_up_to_the_max() -> None:
    # Max 5M / 10M = 0.5, a multiple of the step: it is not repeated.
    curve = loan_to_value_curve(
        Config(home_price=10e6), max_loan=5e6, step=0.1
    )
    np.testing.assert_allclose(
        curve["loan_to_value_ratio"], [0.0, 0.1, 0.2, 0.3, 0.4, 0.5]
    )


def test_curve_steps_by_one_percentage_point_by_default() -> None:
    # Max 5M / 10M = 0.5, step 0.01: the ratios are 0.00, 0.01, ..., 0.50.
    curve = loan_to_value_curve(Config(home_price=10e6), max_loan=5e6)
    np.testing.assert_allclose(
        curve["loan_to_value_ratio"], np.arange(51) / 100
    )


def test_curve_ends_at_a_max_between_steps() -> None:
    # Max 2.55M / 10M = 0.255, between the steps 0.2 and 0.3.
    curve = loan_to_value_curve(
        Config(home_price=10e6), max_loan=2.55e6, step=0.1
    )
    np.testing.assert_allclose(
        curve["loan_to_value_ratio"], [0.0, 0.1, 0.2, 0.255]
    )


def test_curve_ends_at_the_realkredit_limit() -> None:
    # The household could borrow 9M, more than 80 % of 7.3M.
    curve = loan_to_value_curve(
        Config(home_price=7.3e6), max_loan=9e6, step=0.1
    )
    assert curve["loan_to_value_ratio"].iloc[-1] == pytest.approx(0.8)


def test_curve_has_no_point_above_the_realkredit_limit() -> None:
    # The last point is the limit itself (0.8 * 7.3M), which is allowed.
    curve = loan_to_value_curve(
        Config(home_price=7.3e6), max_loan=9e6, step=0.1
    )
    assert Status.ABOVE_LTV_LIMIT not in set(curve["status"])


def test_curve_loan_is_the_ratio_times_the_price() -> None:
    curve = loan_to_value_curve(
        Config(home_price=10e6), max_loan=5e6, step=0.1
    )
    np.testing.assert_allclose(
        curve["loan_amount"], curve["loan_to_value_ratio"] * 10e6
    )


def test_curve_values_are_the_base_scenarios_with_each_loan() -> None:
    # Ratios 0, 0.4 and 0.8 of 6M. Each point is the base scenario with
    # the point's loan, so its outcome is final_outcome of that Config.
    base = Config(home_price=6e6, financial_return_rate=0.05, loan_amount=3e6)
    curve = loan_to_value_curve(base, max_loan=5e6, step=0.4)
    assert len(curve) == 3
    for loan, value, status in zip(
        curve["loan_amount"], curve["final_net_worth"], curve["status"]
    ):
        expected_value, expected_status = final_outcome(
            Config(
                home_price=6e6, financial_return_rate=0.05, loan_amount=loan
            )
        )
        assert status == expected_status
        np.testing.assert_allclose(value, expected_value)


def test_curve_does_not_depend_on_the_base_loan() -> None:
    small, large = (
        loan_to_value_curve(
            Config(home_price=10e6, loan_amount=loan), max_loan=5e6, step=0.1
        )
        for loan in (1e6, 8e6)
    )
    pd.testing.assert_frame_equal(small, large)


def test_curve_has_the_payments_of_the_scenarios() -> None:
    # Loans of 0, 40 and 80 % of 6M, with enough cash for each. 15,000 a
    # month after expenses cannot pay the largest loan: a shortfall.
    base = Config(
        home_price=6e6,
        init_cash=7e6,
        init_net_monthly_income=35_000,
        loan_amount=3e6,
    )
    curve = loan_to_value_curve(base, max_loan=4.8e6, step=0.4)
    assert list(curve["status"]) == [Status.OK, Status.OK, Status.SHORTFALL]
    # The price minus the loan: 6M - 0, 6M - 2.4M and 6M - 4.8M.
    np.testing.assert_allclose(curve["down_payment"], [6e6, 3.6e6, 1.2e6])
    np.testing.assert_allclose(
        curve["first_monthly_payment"],
        [
            _results(
                Config(
                    home_price=6e6,
                    init_cash=7e6,
                    init_net_monthly_income=35_000,
                    loan_amount=loan,
                )
            ).first_monthly_payment
            for loan in (0.0, 2.4e6, 4.8e6)
        ],
    )


def test_curve_values_are_nan_only_when_the_cash_is_too_low() -> None:
    curve = loan_to_value_curve(
        Config(home_price=7e6), max_loan=5e6, step=0.05
    )
    unaffordable = curve["status"] == Status.UNAFFORDABLE
    assert set(unaffordable) == {True, False}
    for column in ["final_net_worth", "down_payment", "first_monthly_payment"]:
        assert list(curve[column].isna()) == list(unaffordable)


def test_curve_without_a_loan_has_a_single_ratio() -> None:
    # Max 0 / 10M = 0: the only multiple of the step is 0 itself.
    curve = loan_to_value_curve(Config(init_cash=11e6), max_loan=0.0)
    np.testing.assert_allclose(curve["loan_to_value_ratio"], [0.0])


# --- best_ratio_grid ------------------------------------------------------------


def test_best_ratio_grid_has_the_stated_columns() -> None:
    grid = best_ratio_grid(Config(), [10e6], [0.05], max_loan=5e6, step=0.25)
    assert list(grid.columns) == BEST_RATIO_COLUMNS


def test_best_ratio_grid_rows_follow_the_given_prices_then_rates() -> None:
    # Unsorted inputs: the rows keep the given order.
    grid = best_ratio_grid(
        Config(),
        [10e6, 8e6],
        [0.05, 0.03, 0.07],
        max_loan=5e6,
        step=0.25,
    )
    np.testing.assert_allclose(
        grid[["home_price", "home_appreciation_rate"]],
        [
            (10e6, 0.05),
            (10e6, 0.03),
            (10e6, 0.07),
            (8e6, 0.05),
            (8e6, 0.03),
            (8e6, 0.07),
        ],
    )


def test_best_ratio_grid_of_no_prices_is_an_empty_table_with_the_columns() -> (
    None
):
    grid = best_ratio_grid(Config(), [], [0.05], max_loan=5e6)
    assert len(grid) == 0
    assert list(grid.columns) == BEST_RATIO_COLUMNS


def test_best_ratio_grid_rejects_a_value_out_of_its_fields_range() -> None:
    # Config: the home price must be above 0.
    with pytest.raises(ValidationError):
        best_ratio_grid(Config(), [0.0], [0.05], max_loan=5e6)


def test_best_ratio_is_the_best_ok_point_of_the_cells_curve() -> None:
    # The cell's curve is the base scenario with the cell's price and rate.
    grid = best_ratio_grid(Config(), [6e6], [0.03], max_loan=5e6, step=0.05)
    curve = loan_to_value_curve(
        Config(home_price=6e6, home_appreciation_rate=0.03, loan_amount=3e6),
        max_loan=5e6,
        step=0.05,
    )
    ok_points = [
        (value, ratio)
        for ratio, value, status in zip(
            curve["loan_to_value_ratio"],
            curve["final_net_worth"],
            curve["status"],
        )
        if status == Status.OK
    ]
    best_value, best_ratio = max(ok_points)
    row = grid.iloc[0]
    assert row["status"] == Status.OK
    assert row["best_loan_to_value_ratio"] == pytest.approx(best_ratio)
    assert row["final_net_worth"] == pytest.approx(best_value)


def test_best_ratio_skips_a_shortfall_with_a_higher_value() -> None:
    # Low income: the higher ratios have shortfalls, and one of them ends
    # with a higher (rough) net worth than every OK ratio.
    base = Config(
        home_price=6e6,
        loan_amount=3e6,
        init_cash=6e6,
        init_net_monthly_income=35_000,
    )
    curve = loan_to_value_curve(base, max_loan=4.8e6, step=0.2)
    is_ok = curve["status"] == Status.OK
    is_shortfall = curve["status"] == Status.SHORTFALL
    best_ok = curve[is_ok]["final_net_worth"].max()
    assert curve[is_shortfall]["final_net_worth"].max() > best_ok
    grid = best_ratio_grid(base, [6e6], [0.07], max_loan=4.8e6, step=0.2)
    row = grid.iloc[0]
    assert row["status"] == Status.OK
    assert row["final_net_worth"] == pytest.approx(best_ok)


def test_best_ratio_of_a_cell_with_only_shortfalls_is_a_shortfall() -> None:
    # Ratios 0 to 0.5 in steps of 0.125: only 0.5 leaves a down payment
    # (5M) within the 5.1M of cash, and 25,000 of income cannot pay its
    # loan. Affordable, but no OK ratio: SHORTFALL, NaN values.
    base = Config(init_net_monthly_income=25_000)
    grid = best_ratio_grid(base, [10e6], [0.07], max_loan=5e6, step=0.125)
    row = grid.iloc[0]
    assert row["status"] == Status.SHORTFALL
    assert np.isnan(row["best_loan_to_value_ratio"])
    assert np.isnan(row["final_net_worth"])


def test_best_ratio_of_a_home_beyond_reach_is_unaffordable() -> None:
    # 13M: even the full 5M loan leaves an 8M down payment, above the
    # 5.1M of cash. No ratio is affordable: UNAFFORDABLE, NaN values.
    grid = best_ratio_grid(Config(), [13e6], [0.07], max_loan=5e6, step=0.125)
    row = grid.iloc[0]
    assert row["status"] == Status.UNAFFORDABLE
    assert np.isnan(row["best_loan_to_value_ratio"])
    assert np.isnan(row["final_net_worth"])
