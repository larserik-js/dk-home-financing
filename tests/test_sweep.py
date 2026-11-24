import numpy as np
import pytest

from dk_home_financing.config import Config
from dk_home_financing.scenario import calc_results
from dk_home_financing.sweep import (
    MAX_LOAN_TO_VALUE_RATIO,
    Status,
    best_ratio_grid,
    final_outcome,
    loan_to_value_curve,
    max_loan_to_value_ratio,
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


def test_max_ratio_is_the_household_loan_over_the_price() -> None:
    cfg = Config(home_price=10e6, loan_amount=5e6)
    assert max_loan_to_value_ratio(cfg) == pytest.approx(0.5)


def test_max_ratio_is_capped_at_the_realkredit_limit() -> None:
    cfg = Config(home_price=5e6, loan_amount=5e6)
    assert max_loan_to_value_ratio(cfg) == pytest.approx(
        MAX_LOAN_TO_VALUE_RATIO
    )


def test_curve_steps_the_ratios_up_to_the_max() -> None:
    curve = loan_to_value_curve(
        Config(home_price=10e6, loan_amount=5e6), step=0.1
    )
    np.testing.assert_allclose(
        curve["loan_to_value_ratio"], [0.0, 0.1, 0.2, 0.3, 0.4, 0.5]
    )
    np.testing.assert_allclose(
        curve["loan_amount"], curve["loan_to_value_ratio"] * 10e6
    )


def test_curve_ends_at_a_max_between_steps() -> None:
    curve = loan_to_value_curve(
        Config(home_price=10e6, loan_amount=2.55e6), step=0.1
    )
    np.testing.assert_allclose(
        curve["loan_to_value_ratio"], [0.0, 0.1, 0.2, 0.255]
    )


def test_curve_values_match_the_scenarios() -> None:
    base = Config(home_price=6e6)
    curve = loan_to_value_curve(base, step=0.4)
    for loan, value, status in zip(
        curve["loan_amount"], curve["final_net_worth"], curve["status"]
    ):
        expected = final_outcome(Config(home_price=6e6, loan_amount=loan))
        assert status == expected[1]
        np.testing.assert_allclose(value, expected[0])


def test_curve_without_a_loan_has_a_single_ratio() -> None:
    curve = loan_to_value_curve(Config(loan_amount=0.0, init_cash=11e6))
    assert list(curve["loan_to_value_ratio"]) == [0.0]


def test_best_ratio_is_the_best_ok_point_of_the_curve() -> None:
    base = Config(home_price=6e6)
    grid = best_ratio_grid(base, [6e6], [0.07], step=0.05)
    curve = loan_to_value_curve(base, step=0.05)
    ok = curve[curve["status"] == Status.OK]
    best = ok.loc[ok["final_net_worth"].idxmax()]
    row = grid.iloc[0]
    assert row["status"] == Status.OK
    assert row["best_loan_to_value_ratio"] == pytest.approx(
        best["loan_to_value_ratio"]
    )
    assert row["final_net_worth"] == pytest.approx(best["final_net_worth"])


def test_best_ratio_grid_has_one_row_per_combination() -> None:
    grid = best_ratio_grid(Config(), [8e6, 10e6], [0.03, 0.05], step=0.25)
    assert list(grid.columns) == [
        "home_price",
        "home_appreciation_rate",
        "best_loan_to_value_ratio",
        "final_net_worth",
        "status",
    ]
    assert len(grid) == 4


def test_best_ratio_ignores_shortfalls() -> None:
    # Only the highest ratio is affordable, and it has a shortfall.
    base = Config(init_net_monthly_income=25_000)
    grid = best_ratio_grid(base, [10e6], [0.07], step=0.125)
    row = grid.iloc[0]
    assert row["status"] == Status.SHORTFALL
    assert np.isnan(row["best_loan_to_value_ratio"])
    assert np.isnan(row["final_net_worth"])


def test_best_ratio_of_a_home_beyond_reach_is_unaffordable() -> None:
    grid = best_ratio_grid(Config(), [13e6], [0.07], step=0.125)
    assert grid.iloc[0]["status"] == Status.UNAFFORDABLE
