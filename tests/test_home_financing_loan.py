import numpy as np
import pytest
from pydantic import ValidationError

from dk_home_financing import home_financing
from dk_home_financing.home_financing import Config, calc_results

# Defaults: home price 10M, loan 5M, so the loan-to-value ratio is 0.5.

# Kurstab (2 %) + kursskæring (0.25 %) of the nominal loan amount.
DEFAULT_INIT_PRINCIPAL = 5e6 + 0.02 * 5e6 + 0.0025 * 5e6

# Reduced tinglysningsafgift + ekspeditionsgebyr + kurtage + kurssikring
# + lawyer fees.
DEFAULT_FEES = (
    0.25 * (1825 + 0.0125 * 5e6) + 9000 + 0.0015 * 5e6 + 0.005 * 5e6 + 8000
)


@pytest.fixture
def results() -> home_financing.Results:
    results = calc_results(Config())
    assert results is not None
    return results


# --- Config -----------------------------------------------------------------


def test_every_config_field_has_a_default_and_help_text() -> None:
    for name, field in Config.model_fields.items():
        assert field.default is not None, name
        assert field.description, name


@pytest.mark.parametrize(
    "invalid",
    [
        {"home_price": 0.0},
        {"init_cash": -1.0},
        {"loan_amount": -1.0},
        {"n_years": 0},
        {"interest_only_years": -1},
        {"loan_interest_rate": -0.01},
        {"inflation_rate": -1.0},
    ],
)
def test_config_rejects_out_of_range_values(invalid: dict[str, float]) -> None:
    with pytest.raises(ValidationError, match=next(iter(invalid))):
        Config.model_validate(invalid)


def test_config_rejects_interest_only_years_not_below_duration() -> None:
    with pytest.raises(
        ValidationError, match="interest-only period must be shorter"
    ):
        Config(n_years=10, interest_only_years=10)


def test_config_rejects_unknown_fields() -> None:
    with pytest.raises(ValidationError, match="home_prise"):
        Config.model_validate({"home_prise": 1e7})


# --- Realkredit loan --------------------------------------------------------


def test_loan_to_value_ratio_and_down_payment(
    results: home_financing.Results,
) -> None:
    loan = results.realkredit_loan
    assert loan.loan_to_value_ratio == pytest.approx(0.5)
    assert loan.down_payment == pytest.approx(5e6)


def test_init_principal_includes_kurstab_and_kursskaering(
    results: home_financing.Results,
) -> None:
    assert results.realkredit_loan.init_principal == pytest.approx(
        DEFAULT_INIT_PRINCIPAL
    )


def test_fees(results: home_financing.Results) -> None:
    assert results.realkredit_loan.fees == pytest.approx(DEFAULT_FEES)


@pytest.mark.parametrize(
    "loan_amount, expected_bidrag",
    [
        # All of the loan is in the lowest bracket (up to 40 %).
        (3e6, 0.0033),
        # 40 % at 0.33 %, 10 % at 0.8 %, weighted by share of the loan.
        (5e6, (0.4 * 0.0033 + 0.1 * 0.008) / 0.5),
        # Exactly the top of the highest bracket (80 %).
        (8e6, (0.4 * 0.0033 + 0.2 * 0.008 + 0.2 * 0.01) / 0.8),
    ],
)
def test_interest_rate_adds_weighted_bidrag(
    loan_amount: float, expected_bidrag: float
) -> None:
    # Enough cash and income that every loan amount is feasible.
    cfg = Config(
        loan_amount=loan_amount,
        init_cash=1e7,
        init_net_monthly_income=100_000,
    )
    results = calc_results(cfg)
    assert results is not None
    assert results.realkredit_loan.interest_rate_with_bidrag == pytest.approx(
        cfg.loan_interest_rate + expected_bidrag
    )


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
        DEFAULT_INIT_PRINCIPAL
    )


def test_amortized_loan_uses_interest_rate_with_bidrag(
    results: home_financing.Results,
) -> None:
    first_interest = results.amortized_loan.payment_schedule[
        "interest_values"
    ][1]
    expected = (
        DEFAULT_INIT_PRINCIPAL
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
    expected = 5_100_000 - 5e6 - DEFAULT_FEES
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
