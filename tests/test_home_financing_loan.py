import numpy as np
import pytest

from dk_home_financing import home_financing
from dk_home_financing.config import Config
from dk_home_financing.home_financing import calc_results

# Defaults: home price 10M, loan 5M, so the loan-to-value ratio is 0.5.


@pytest.fixture
def results() -> home_financing.Results:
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
    results: home_financing.Results,
) -> None:
    sched = results.amortized_loan.payment_schedule
    assert sched["principal_values"].sum() == pytest.approx(
        results.realkredit_loan.init_principal
    )


def test_amortized_loan_uses_interest_rate_with_bidrag(
    results: home_financing.Results,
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
    results: home_financing.Results,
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
    assert home_financing._first_shortfall_month(monthly_funds) == 2
