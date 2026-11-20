import numpy as np
import pytest

from dk_home_financing.config import Config
from dk_home_financing.home_financing import calc_results


# --- Home taxes -------------------------------------------------------------


def test_home_taxes_reduce_monthly_funds() -> None:
    with_cheap_home = calc_results(Config(home_price=9e6, loan_amount=4e6))
    with_default_home = calc_results(Config())
    assert with_cheap_home is not None
    assert with_default_home is not None
    # Same down payment (5M), so the difference in month 1 comes from the
    # smaller loan payment and the lower home taxes.
    assert (
        with_cheap_home.monthly_funds.values[1]
        > with_default_home.monthly_funds.values[1]
    )


# --- Monthly funds ----------------------------------------------------------


def test_inflation_raises_living_expenses_from_the_second_year() -> None:
    without_inflation = calc_results(Config(inflation_rate=0.0))
    with_inflation = calc_results(Config(inflation_rate=0.02))
    assert without_inflation is not None
    assert with_inflation is not None
    funds_diff = (
        without_inflation.monthly_funds.values
        - with_inflation.monthly_funds.values
    )
    # Default living expenses are 20,000 a month.
    np.testing.assert_allclose(funds_diff[:13], 0.0, atol=1e-6)
    np.testing.assert_allclose(funds_diff[13:25], 20_000 * 0.02)


# --- Net investment values --------------------------------------------------


def test_two_adults_end_with_more_investments_than_one() -> None:
    one_adult = calc_results(Config(n_adults=1))
    two_adults = calc_results(Config(n_adults=2))
    assert one_adult is not None and two_adults is not None
    assert (
        two_adults.net_investment_values.values[-1]
        > one_adult.net_investment_values.values[-1]
    )


# --- Total values -----------------------------------------------------------


def test_total_value_is_home_plus_investments_minus_remaining_debt() -> None:
    results = calc_results(Config())
    assert results is not None
    total = results.total_values.values
    # The loan's values are the remaining debt as negative numbers.
    expected_start = (
        results.home_values.values[0]
        + results.net_investment_values.values[0]
        + results.amortized_loan.values[0]
    )
    expected_end = (
        results.home_values.values[-1]
        + results.net_investment_values.values[-1]
        + results.amortized_loan.values[-1]
    )
    assert total[0] == pytest.approx(expected_start)
    assert total[-1] == pytest.approx(expected_end)


def test_loan_is_fully_repaid_at_the_end() -> None:
    results = calc_results(Config())
    assert results is not None
    assert results.amortized_loan.values[0] < 0.0
    assert results.amortized_loan.values[-1] == pytest.approx(0.0, abs=1e-3)
