import numpy as np
import pytest

from dk_home_financing import scenario
from dk_home_financing.config import Config
from dk_home_financing.scenario import Results, calc_results

# Defaults: home price 10M, loan 5M, so the loan-to-value ratio is 0.5.


@pytest.fixture
def results() -> Results:
    results = calc_results(Config())
    assert results is not None
    return results


# --- Realkredit loan ---------------------------------------------------------


def test_buying_without_a_loan_has_no_bidrag_and_finite_values() -> None:
    # Enough cash to pay the full price and the fees of a zero loan.
    cfg = Config(loan_amount=0.0, init_cash=1.2e7)
    results = calc_results(cfg)
    assert results is not None
    assert results.realkredit_loan.interest_rate_with_bidrag == pytest.approx(
        cfg.loan_interest_rate
    )
    assert np.all(np.isfinite(results.total_values.values))


# --- Amortized loan ---------------------------------------------------------


def test_amortized_loan_repays_the_init_principal(
    results: Results,
) -> None:
    sched = results.amortized_loan.payment_schedule
    assert sched["principal_values"].sum() == pytest.approx(
        results.realkredit_loan.init_principal
    )


def test_amortized_loan_uses_interest_rate_with_bidrag(
    results: Results,
) -> None:
    first_interest = results.amortized_loan.payment_schedule[
        "interest_values"
    ][1]
    expected = (
        results.realkredit_loan.init_principal
        * results.realkredit_loan.interest_rate_with_bidrag
        / 12
    )
    assert first_interest == pytest.approx(expected)


def test_interest_only_years_delay_repayment() -> None:
    cfg = Config(interest_only_years=5)
    results = calc_results(cfg)
    assert results is not None
    principal = results.amortized_loan.payment_schedule["principal_values"]
    np.testing.assert_allclose(principal[: 5 * 12 + 1], 0.0)
    assert np.all(principal[5 * 12 + 1 :] > 0.0)


# --- Feasibility ------------------------------------------------------------


def test_cash_after_loan_is_invested_in_the_first_month(
    results: Results,
) -> None:
    monthly_payment = results.amortized_loan.payment_schedule["total_values"]
    # Month 0 holds the initial conditions: no payment and no income, so
    # its funds are only the leftover cash.
    expected = 5_100_000 - 5e6 - results.realkredit_loan.fees
    assert monthly_payment[0] == pytest.approx(0.0)
    assert results.monthly_funds.values[0] == pytest.approx(expected)


def test_no_results_when_cash_does_not_cover_down_payment_and_fees() -> None:
    cfg = Config(init_cash=5e6)
    assert calc_results(cfg) is None


def test_shortfall_from_the_first_month_when_income_is_too_low() -> None:
    # 5,000 a month after living expenses cannot cover the payment.
    results = calc_results(Config(init_net_monthly_income=25_000))
    assert results is not None
    assert results.first_shortfall_month == 1


def test_no_shortfall_when_funds_stay_positive() -> None:
    results = calc_results(Config(init_net_monthly_income=100_000))
    assert results is not None
    assert results.first_shortfall_month is None


def test_first_shortfall_month_is_the_first_negative_month() -> None:
    monthly_funds = np.array([100.0, 5.0, -1.0, 3.0, -2.0])
    assert scenario._first_shortfall_month(monthly_funds) == 2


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


# --- Results properties -----------------------------------------------------


def test_init_investment_is_the_funds_at_the_start(results: Results) -> None:
    assert results.init_investment == pytest.approx(
        results.monthly_funds.values[0]
    )
    assert results.init_investment > 0.0


def test_first_monthly_payment_skips_the_initial_index(
    results: Results,
) -> None:
    payments = results.amortized_loan.payment_schedule["total_values"]
    assert payments[0] == pytest.approx(0.0)
    assert results.first_monthly_payment == pytest.approx(payments[1])
    assert results.first_monthly_payment > 0.0


def test_final_net_worth_is_the_last_total_value(results: Results) -> None:
    assert results.final_net_worth == pytest.approx(
        results.total_values.values[-1]
    )
