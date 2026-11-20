import numpy as np
import pytest

from dk_home_financing.amortization import PaymentSchedule
from dk_home_financing.cashflow import IndexedMonthlyAmounts, MonthlyFunds
from dk_home_financing.home import HomeTaxes, HomeValues
from dk_home_financing.typing_aliases import FloatArray


# --- Indexed monthly amounts ------------------------------------------------


def test_indexed_amounts_have_no_amount_at_index_0() -> None:
    amounts = IndexedMonthlyAmounts(2, 50_000, 0.03)
    assert amounts.values[0] == pytest.approx(0.0)


def test_indexed_amounts_are_flat_within_the_first_year() -> None:
    amounts = IndexedMonthlyAmounts(2, 50_000, 0.03)
    np.testing.assert_allclose(amounts.values[1:13], 50_000)


def test_indexed_amounts_grow_by_the_growth_rate_each_year() -> None:
    amounts = IndexedMonthlyAmounts(2, 50_000, 0.03)
    np.testing.assert_allclose(amounts.values[13:25], 50_000 * 1.03)


# --- Interest deduction -----------------------------------------------------


def _monthly_funds_values(
    monthly_interest: float, n_adults: int = 1
) -> FloatArray:
    # One year with interest only and no home taxes.
    interest_values = np.full(12 + 1, monthly_interest)
    interest_values[0] = 0.0
    payment_schedule: PaymentSchedule = {
        "principal_values": np.zeros(12 + 1),
        "interest_values": interest_values,
        "total_values": interest_values,
    }
    no_home = HomeValues(1, 0.0, 0.0)
    monthly_funds = MonthlyFunds(
        1,
        IndexedMonthlyAmounts(1, 50_000, 0.0),
        IndexedMonthlyAmounts(1, 20_000, 0.0),
        payment_schedule,
        0.0,
        HomeTaxes(1, no_home, 0.0),
        n_adults,
    )
    return monthly_funds.values


@pytest.mark.parametrize("n_adults", [1, 2])
def test_extra_interest_deduction_applies_only_up_to_the_limit(
    n_adults: int,
) -> None:
    # 240,000 of interest a year: kommuneskat on all of it, plus 8 points
    # on the first 50,000 per adult (PSL § 11), spread evenly over the
    # months.
    deduction_values = (
        _monthly_funds_values(20_000.0, n_adults)
        - _monthly_funds_values(0.0, n_adults)
        + 20_000.0
    )
    expected_yearly = 0.2339 * 240_000 + 0.08 * 50_000 * n_adults
    np.testing.assert_allclose(deduction_values[1:], expected_yearly / 12)
