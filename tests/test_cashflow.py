import numpy as np
import pytest

from dk_home_financing import tax
from dk_home_financing.amortization import PaymentSchedule
from dk_home_financing.cashflow import IndexedMonthlyAmounts, MonthlyFunds
from dk_home_financing.home import HomeTaxes, HomeValues
from dk_home_financing.typing_aliases import FloatArray

# Interest deduction (tax module, PSL § 11): kommuneskat on all of the
# year's interest, plus 8 points on the first 50,000 per adult. In 2026
# Copenhagen: 0.3139 below the limit, 0.2339 above it.
RATE_BELOW = tax.INTEREST_DEDUCTION_RATE_BELOW_CUTOFF
RATE_ABOVE = tax.INTEREST_DEDUCTION_RATE_ABOVE_CUTOFF
LIMIT = tax.INTEREST_DEDUCTION_CUTOFF


def _payment_schedule(
    principal: FloatArray, interest: FloatArray
) -> PaymentSchedule:
    # PaymentSchedule: one payment per month, 0 at index 0.
    principal_values = np.concatenate([[0.0], principal])
    interest_values = np.concatenate([[0.0], interest])
    return {
        "principal_values": principal_values,
        "interest_values": interest_values,
        "total_values": principal_values + interest_values,
    }


def _no_payments(n_years: int) -> PaymentSchedule:
    zeros = np.zeros(12 * n_years)
    return _payment_schedule(zeros, zeros)


def _interest_only(monthly_interest: FloatArray) -> PaymentSchedule:
    return _payment_schedule(np.zeros(len(monthly_interest)), monthly_interest)


def _home_taxes(n_years: int, home_price: float) -> HomeTaxes:
    home_values = HomeValues(n_years, home_price, 0.0)
    return HomeTaxes(n_years, home_values, 0.0)


def _monthly_funds(
    n_years: int = 1,
    income: IndexedMonthlyAmounts | None = None,
    expenses: IndexedMonthlyAmounts | None = None,
    payment_schedule: PaymentSchedule | None = None,
    cash_after_loan: float = 0.0,
    home_taxes: HomeTaxes | None = None,
    n_adults: int = 1,
) -> MonthlyFunds:
    # Defaults: no income, no expenses, no loan and no home (a home value
    # of 0 has no taxes), so each test sets only the term it is about.
    return MonthlyFunds(
        n_years,
        income or IndexedMonthlyAmounts(n_years, 0.0, 0.0),
        expenses or IndexedMonthlyAmounts(n_years, 0.0, 0.0),
        payment_schedule or _no_payments(n_years),
        cash_after_loan,
        home_taxes or _home_taxes(n_years, 0.0),
        n_adults,
    )


def _deductions(monthly_interest: FloatArray, n_adults: int = 1) -> FloatArray:
    # With only interest-only payments, each month's funds are its
    # deduction minus its interest.
    n_years = len(monthly_interest) // 12
    funds = _monthly_funds(
        n_years,
        payment_schedule=_interest_only(monthly_interest),
        n_adults=n_adults,
    )
    deductions: FloatArray = funds.values[1:] + monthly_interest
    return deductions


# --- Indexed monthly amounts ------------------------------------------------


def test_indexed_amounts_are_monthly() -> None:
    # MonthlySequence: 12 * n_years + 1 points, 0 to n_years.
    amounts = IndexedMonthlyAmounts(2, 50_000, 0.03)
    np.testing.assert_allclose(amounts.ts, np.arange(25) / 12)


def test_indexed_amounts_have_no_amount_at_index_0() -> None:
    amounts = IndexedMonthlyAmounts(2, 50_000, 0.03)
    assert amounts.values[0] == pytest.approx(0.0)


def test_indexed_amounts_are_flat_within_the_first_year() -> None:
    amounts = IndexedMonthlyAmounts(2, 50_000, 0.03)
    np.testing.assert_allclose(amounts.values[1:13], 50_000)


@pytest.mark.parametrize("growth_rate", [-0.02, 0.0, 0.03])
def test_indexed_amounts_compound_by_the_growth_rate_each_year(
    growth_rate: float,
) -> None:
    # Index 0 has no amount, so the 12 * 3 amounts after it are the three
    # simulated years, 12 months each: year k (1 to 3) is months
    # 12 * (k - 1) + 1 to 12 * k, at 50,000 * (1 + r) ** (k - 1)
    # (one constant effective annual rate, compounded yearly, ADR 0004).
    amounts = IndexedMonthlyAmounts(3, 50_000, growth_rate)
    for year in [1, 2, 3]:
        months = amounts.values[12 * year - 11 : 12 * year + 1]
        np.testing.assert_allclose(
            months, 50_000 * (1 + growth_rate) ** (year - 1)
        )


# --- Monthly funds: time points and the start -------------------------------


def test_monthly_funds_are_monthly() -> None:
    # MonthlySequence: 12 * n_years + 1 points, 0 to n_years.
    funds = _monthly_funds(n_years=2)
    np.testing.assert_allclose(funds.ts, np.arange(25) / 12)


def test_index_0_holds_the_cash_after_loan() -> None:
    # Every other term is non-zero in the months after index 0.
    funds = _monthly_funds(
        income=IndexedMonthlyAmounts(1, 50_000, 0.0),
        expenses=IndexedMonthlyAmounts(1, 20_000, 0.0),
        payment_schedule=_interest_only(np.full(12, 5_000.0)),
        cash_after_loan=1_234_567.0,
        home_taxes=_home_taxes(1, 1e7),
    )
    assert funds.values[0] == pytest.approx(1_234_567.0)


def test_the_cash_after_loan_does_not_change_the_later_months() -> None:
    income = IndexedMonthlyAmounts(1, 50_000, 0.0)
    without_cash = _monthly_funds(income=income, cash_after_loan=0.0)
    with_cash = _monthly_funds(income=income, cash_after_loan=1_234_567.0)
    np.testing.assert_allclose(with_cash.values[1:], without_cash.values[1:])


# --- Monthly funds: income, expenses, loan payments and home taxes ----------


def test_without_loan_or_home_the_funds_are_income_minus_expenses() -> None:
    # Year 1: 50,000 - 20,000 = 30,000. Year 2: income 50,000 * 1.03 =
    # 51,500 and expenses 20,000 * 1.02 = 20,400, so 31,100.
    funds = _monthly_funds(
        n_years=2,
        income=IndexedMonthlyAmounts(2, 50_000, 0.03),
        expenses=IndexedMonthlyAmounts(2, 20_000, 0.02),
    )
    np.testing.assert_allclose(funds.values[1:13], 30_000)
    np.testing.assert_allclose(funds.values[13:25], 31_100)


def test_funds_are_negative_when_expenses_exceed_income() -> None:
    # A shortfall: 20,000 - 25,000 = -5,000 each month.
    funds = _monthly_funds(
        income=IndexedMonthlyAmounts(1, 20_000, 0.0),
        expenses=IndexedMonthlyAmounts(1, 25_000, 0.0),
    )
    np.testing.assert_allclose(funds.values[1:], -5_000)


def test_loan_payments_are_subtracted() -> None:
    # Principal only (no interest, so no deduction): 50,000 - 20,000 -
    # 1,000 = 29,000 each month.
    funds = _monthly_funds(
        income=IndexedMonthlyAmounts(1, 50_000, 0.0),
        expenses=IndexedMonthlyAmounts(1, 20_000, 0.0),
        payment_schedule=_payment_schedule(np.full(12, 1_000.0), np.zeros(12)),
    )
    np.testing.assert_allclose(funds.values[1:], 29_000)


def test_home_taxes_are_subtracted() -> None:
    # 50,000 - 20,000 = 30,000, minus each month's home taxes.
    home_taxes = _home_taxes(2, 1e7)
    funds = _monthly_funds(
        n_years=2,
        income=IndexedMonthlyAmounts(2, 50_000, 0.0),
        expenses=IndexedMonthlyAmounts(2, 20_000, 0.0),
        home_taxes=home_taxes,
    )
    np.testing.assert_allclose(
        funds.values[1:], 30_000 - home_taxes.values[1:]
    )


# --- Monthly funds: the interest deduction ----------------------------------


def test_interest_below_the_limit_is_deducted_at_the_higher_rate() -> None:
    # 3,000 a month, 36,000 a year: below 50,000, so 0.3139 * 36,000 =
    # 11,300.4 for the year.
    deductions = _deductions(np.full(12, 3_000.0))
    assert deductions.sum() == pytest.approx(RATE_BELOW * 36_000)


@pytest.mark.parametrize("n_adults", [1, 2])
def test_interest_at_the_limit_is_deducted_entirely_at_the_higher_rate(
    n_adults: int,
) -> None:
    # The limit is 50,000 per adult (ADR 0003): a year's interest of
    # 50,000 * n_adults is all at 0.3139.
    yearly_interest = LIMIT * n_adults
    deductions = _deductions(np.full(12, yearly_interest / 12), n_adults)
    assert deductions.sum() == pytest.approx(RATE_BELOW * yearly_interest)


def test_the_limit_applies_to_the_years_interest_not_to_each_month() -> None:
    # PSL § 11: the limit is per year. 10,000 in each of the first six
    # months, 60,000 for the year: 0.3139 * 50,000 + 0.2339 * 10,000 =
    # 18,034. A limit per month would give 0.3139 * 60,000 = 18,834 (full
    # limit each month) or 0.3139 * 25,000 + 0.2339 * 35,000 = 16,034
    # (1/12 of it).
    monthly_interest = np.concatenate([np.full(6, 10_000.0), np.zeros(6)])
    deductions = _deductions(monthly_interest)
    assert deductions.sum() == pytest.approx(
        RATE_BELOW * 50_000 + RATE_ABOVE * 10_000
    )


def test_the_interest_deduction_limit_is_not_indexed() -> None:
    # Architecture, Modeling principles: the 50,000 limit is fixed by law.
    # 5,000 a month, 60,000 a year, gives 18,034 in each of the two years
    # (see above), whichever 12 months make up a year.
    deductions = _deductions(np.full(24, 5_000.0))
    assert deductions.sum() == pytest.approx(
        2 * (RATE_BELOW * 50_000 + RATE_ABOVE * 10_000)
    )


@pytest.mark.parametrize("n_adults", [1, 2])
def test_extra_interest_deduction_applies_only_up_to_the_limit(
    n_adults: int,
) -> None:
    # MonthlyFunds docstring: the deduction is paid in 12 equal parts.
    # 240,000 of interest a year: kommuneskat on all of it, plus 8 points
    # on the first 50,000 per adult (PSL § 11), 1/12 of it each month.
    deductions = _deductions(np.full(12, 20_000.0), n_adults)
    expected_yearly = RATE_ABOVE * 240_000 + 0.08 * LIMIT * n_adults
    np.testing.assert_allclose(deductions, expected_yearly / 12)


def test_each_years_deduction_follows_that_years_interest() -> None:
    # MonthlyFunds docstring: year k's deduction is computed on year k's
    # interest and paid in 12 equal parts over the same months. The
    # interest falls every half-year, but the deduction only every year.
    # One adult; the interest is above the 50,000 limit in years 1 and 2
    # and below it in year 3:
    # Year 1: 6 * 10,000 + 6 * 6,000 = 96,000, so 0.3139 * 50,000 +
    #         0.2339 * 46,000 = 26,454.4.
    # Year 2: 6 * 6,000 + 6 * 4,000 = 60,000, so 0.3139 * 50,000 +
    #         0.2339 * 10,000 = 18,034.
    # Year 3: 6 * 3,000 + 6 * 1,000 = 24,000, so 0.3139 * 24,000 = 7,533.6.
    half_years = [10_000.0, 6_000.0, 6_000.0, 4_000.0, 3_000.0, 1_000.0]
    deductions = _deductions(np.repeat(half_years, 6))
    expected_yearly = np.array(
        [
            RATE_BELOW * 50_000 + RATE_ABOVE * 46_000,
            RATE_BELOW * 50_000 + RATE_ABOVE * 10_000,
            RATE_BELOW * 24_000,
        ]
    )
    np.testing.assert_allclose(deductions, np.repeat(expected_yearly / 12, 12))
