import numpy as np
import pytest

from dk_home_financing.amortization import AmortizedLoan, annuity_payment


def test_total_values_add_to_principal_and_interest() -> None:
    amortized_loan = AmortizedLoan(
        init_principal=5e6, nominal_interest_rate=0.04, loan_duration=30
    )
    sched = amortized_loan.payment_schedule
    total_values_add_to_principal_and_interest = np.allclose(
        sched["total_values"],
        sched["principal_values"] + sched["interest_values"],
    )
    assert total_values_add_to_principal_and_interest


def test_annuity_payments_discount_back_to_the_principal() -> None:
    monthly_rate = 0.04 / 12
    n_months = 360
    payment = annuity_payment(1e6, monthly_rate, n_months)
    months = np.arange(1, n_months + 1)
    present_value = np.sum(payment / (1 + monthly_rate) ** months)
    assert present_value == pytest.approx(1e6)


def test_annuity_payment_scales_elementwise_with_principal_arrays() -> None:
    principals = np.array([1e6, 2e6, 5e6])
    payments = annuity_payment(principals, 0.04 / 12, 360)
    expected = [annuity_payment(p, 0.04 / 12, 360) for p in principals]
    np.testing.assert_allclose(payments, expected)


def test_loan_payment_after_interest_only_period_is_the_annuity() -> None:
    loan = AmortizedLoan(
        init_principal=5e6,
        nominal_interest_rate=0.04,
        loan_duration=30,
        n_interest_only_years=10,
    )
    expected = annuity_payment(5e6, 0.04 / 12, 20 * 12)
    assert loan.monthly_payment_after_interest_only_period == pytest.approx(
        expected
    )
