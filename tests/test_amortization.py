import numpy as np
import pytest

from dk_home_financing.amortization import AmortizedLoan, annuity_payment

# Hand-checkable loan: 12,000 DKK at a nominal 12 % a year, so a monthly
# rate of 0.12 / 12 = 1 % (module docstring, ADR 0001). The annuity over
# 12 months is P * r * (1 + r) ** n / ((1 + r) ** n - 1) with
# 1.01 ** 12 = 1.126825: 120 * 1.126825 / 0.126825 = 1066.19 DKK.
PRINCIPAL = 12_000.0
NOMINAL_RATE = 0.12
MONTHLY_RATE = 0.01
ANNUITY_12_MONTHS = 1066.19


# annuity_payment


def test_annuity_payment_matches_the_textbook_mortgage_value() -> None:
    # 100,000 at a nominal 6 % (0.5 % a month) over 30 years: the
    # standard textbook payment is 599.55.
    payment = annuity_payment(100_000.0, 0.005, 360)
    assert payment == pytest.approx(599.55, abs=0.01)


def test_annuity_payment_over_two_months_repays_the_principal() -> None:
    # 1000 at 10 % a month: P / 1.1 + P / 1.21 = 1000, so
    # P = 1210 / 2.1 = 576.19.
    payment = annuity_payment(1000.0, 0.10, 2)
    assert payment == pytest.approx(1210 / 2.1)


def test_annuity_payments_discount_back_to_the_principal() -> None:
    monthly_rate = 0.04 / 12
    n_months = 360
    payment = annuity_payment(1e6, monthly_rate, n_months)
    months = np.arange(1, n_months + 1)
    present_value = np.sum(payment / (1 + monthly_rate) ** months)
    assert present_value == pytest.approx(1e6)


def test_annuity_payment_applies_elementwise_to_principal_arrays() -> None:
    # 599.55 per 100,000 (textbook value above), so twice that for
    # 200,000.
    payments = annuity_payment(np.array([100_000.0, 200_000.0]), 0.005, 360)
    np.testing.assert_allclose(payments, [599.55, 1199.10], atol=0.01)


def test_annuity_payment_at_zero_rate_splits_the_principal_evenly() -> None:
    # Config.loan_interest_rate allows 0 %; without interest the fixed
    # payment that repays 1200 over 12 months is 1200 / 12 = 100.
    payment = annuity_payment(1200.0, 0.0, 12)
    assert payment == pytest.approx(100.0)


# AmortizedLoan: rate and payment


def test_monthly_interest_rate_is_the_nominal_rate_divided_by_12() -> None:
    loan = AmortizedLoan(PRINCIPAL, NOMINAL_RATE, loan_duration=1)
    assert loan.monthly_interest_rate == pytest.approx(MONTHLY_RATE)


def test_payment_without_interest_only_period_is_the_full_annuity() -> None:
    loan = AmortizedLoan(PRINCIPAL, NOMINAL_RATE, loan_duration=1)
    assert loan.monthly_payment_after_interest_only_period == pytest.approx(
        ANNUITY_12_MONTHS, abs=0.01
    )


def test_loan_payment_after_interest_only_period_is_the_annuity() -> None:
    # Two years with one interest-only year: the annuity runs over the
    # remaining 12 months only, so it is the 12-month value.
    loan = AmortizedLoan(
        PRINCIPAL,
        NOMINAL_RATE,
        loan_duration=2,
        n_interest_only_years=1,
    )
    assert loan.monthly_payment_after_interest_only_period == pytest.approx(
        ANNUITY_12_MONTHS, abs=0.01
    )


# AmortizedLoan: validation. The accepted boundaries are covered by the
# other tests: an interest-only period of 0 years (the default, e.g. in
# the one-year loans below) and one year shorter than the loan (1 of 2).


def test_interest_only_period_as_long_as_the_loan_is_rejected() -> None:
    with pytest.raises(ValueError, match="n_interest_only_years"):
        AmortizedLoan(
            PRINCIPAL,
            NOMINAL_RATE,
            loan_duration=2,
            n_interest_only_years=2,
        )


def test_interest_only_period_longer_than_the_loan_is_rejected() -> None:
    with pytest.raises(ValueError, match="n_interest_only_years"):
        AmortizedLoan(
            PRINCIPAL,
            NOMINAL_RATE,
            loan_duration=2,
            n_interest_only_years=3,
        )


def test_negative_interest_only_period_is_rejected() -> None:
    with pytest.raises(ValueError, match="n_interest_only_years"):
        AmortizedLoan(
            PRINCIPAL,
            NOMINAL_RATE,
            loan_duration=2,
            n_interest_only_years=-1,
        )


def test_zero_year_loan_is_rejected() -> None:
    with pytest.raises(ValueError, match="loan_duration"):
        AmortizedLoan(PRINCIPAL, NOMINAL_RATE, loan_duration=0)


# AmortizedLoan: payment schedule


def test_schedule_has_one_entry_per_time_point() -> None:
    # 12 * 2 + 1 = 25 entries: index 0 plus one payment per month.
    loan = AmortizedLoan(PRINCIPAL, NOMINAL_RATE, loan_duration=2)
    sched = loan.payment_schedule
    for key in ("principal_values", "interest_values", "total_values"):
        assert sched[key].shape == (25,)


def test_schedule_is_zero_at_index_0() -> None:
    loan = AmortizedLoan(PRINCIPAL, NOMINAL_RATE, loan_duration=1)
    sched = loan.payment_schedule
    assert sched["principal_values"][0] == pytest.approx(0.0)
    assert sched["interest_values"][0] == pytest.approx(0.0)
    assert sched["total_values"][0] == pytest.approx(0.0)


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


def test_first_payment_splits_into_interest_and_principal() -> None:
    # Month 0 (index 1): interest 1 % of 12,000 = 120; the rest of the
    # 1066.19 annuity, 946.19, repays principal.
    loan = AmortizedLoan(PRINCIPAL, NOMINAL_RATE, loan_duration=1)
    sched = loan.payment_schedule
    assert sched["interest_values"][1] == pytest.approx(120.0)
    assert sched["principal_values"][1] == pytest.approx(946.19, abs=0.01)


def test_every_repayment_month_pays_the_same_total() -> None:
    loan = AmortizedLoan(PRINCIPAL, NOMINAL_RATE, loan_duration=1)
    totals = loan.payment_schedule["total_values"][1:]
    np.testing.assert_allclose(totals, ANNUITY_12_MONTHS, atol=0.01)


def test_interest_is_the_monthly_rate_on_the_debt_at_the_month_start() -> None:
    # Index m + 1 holds month m's payment; the debt at index m is the
    # remaining debt when month m starts.
    loan = AmortizedLoan(PRINCIPAL, NOMINAL_RATE, loan_duration=2)
    interest = loan.payment_schedule["interest_values"][1:]
    debt_at_month_start = -loan.values[:-1]
    np.testing.assert_allclose(interest, MONTHLY_RATE * debt_at_month_start)


def test_principal_payments_add_up_to_the_loan() -> None:
    loan = AmortizedLoan(PRINCIPAL, NOMINAL_RATE, loan_duration=2)
    principal_paid = loan.payment_schedule["principal_values"].sum()
    assert principal_paid == pytest.approx(PRINCIPAL)


def test_interest_only_months_pay_interest_on_the_full_principal() -> None:
    # Months 0-11 (indices 1-12): 1 % of 12,000 = 120 interest, no
    # principal.
    loan = AmortizedLoan(
        PRINCIPAL,
        NOMINAL_RATE,
        loan_duration=2,
        n_interest_only_years=1,
    )
    sched = loan.payment_schedule
    np.testing.assert_allclose(sched["interest_values"][1:13], 120.0)
    np.testing.assert_allclose(sched["principal_values"][1:13], 0.0)


def test_repayment_months_after_interest_only_pay_the_annuity() -> None:
    loan = AmortizedLoan(
        PRINCIPAL,
        NOMINAL_RATE,
        loan_duration=2,
        n_interest_only_years=1,
    )
    totals = loan.payment_schedule["total_values"][13:]
    np.testing.assert_allclose(totals, ANNUITY_12_MONTHS, atol=0.01)


# AmortizedLoan: remaining debt


def test_loan_is_a_monthly_sequence_over_the_loan_duration() -> None:
    # 12 * 2 + 1 = 25 points from 0 to 2 years.
    loan = AmortizedLoan(PRINCIPAL, NOMINAL_RATE, loan_duration=2)
    np.testing.assert_allclose(loan.ts, np.arange(25) / 12)
    assert loan.values.shape == (25,)


def test_debt_starts_at_minus_the_principal() -> None:
    loan = AmortizedLoan(PRINCIPAL, NOMINAL_RATE, loan_duration=1)
    assert loan.values[0] == pytest.approx(-PRINCIPAL)


def test_debt_after_first_month_drops_by_its_principal_payment() -> None:
    # 12,000 - 946.19 = 11,053.81 left, as debt.
    loan = AmortizedLoan(PRINCIPAL, NOMINAL_RATE, loan_duration=1)
    assert loan.values[1] == pytest.approx(-11_053.81, abs=0.01)


def test_debt_is_repaid_at_the_end_of_the_loan() -> None:
    loan = AmortizedLoan(PRINCIPAL, NOMINAL_RATE, loan_duration=2)
    assert loan.values[-1] == pytest.approx(0.0, abs=1e-6)


def test_debt_is_never_positive() -> None:
    loan = AmortizedLoan(PRINCIPAL, NOMINAL_RATE, loan_duration=2)
    assert np.all(loan.values <= 1e-6)


def test_debt_stays_at_the_principal_during_interest_only_period() -> None:
    # Indices 0-12: the start and the 12 interest-only months.
    loan = AmortizedLoan(
        PRINCIPAL,
        NOMINAL_RATE,
        loan_duration=2,
        n_interest_only_years=1,
    )
    np.testing.assert_allclose(loan.values[:13], -PRINCIPAL)
