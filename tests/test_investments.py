import numpy as np
import pytest

from dk_home_financing import tax
from dk_home_financing.investments import NetFinancialValues
from dk_home_financing.typing_aliases import FloatArray

# Equity tax (tax module, 2026): 27 % up to 79,400 DKK of a year's gain
# per adult, 42 % above it.
RATE_LOW = tax.EQUITY_TAX_RATE_LOW
RATE_HIGH = tax.EQUITY_TAX_RATE_HIGH
CUTOFF = tax.EQUITY_TAX_CUTOFF

# An effective annual rate whose monthly rate is exactly 1 % (ADR 0001:
# monthly rate = (1 + r) ** (1 / 12) - 1).
ONE_PERCENT_A_MONTH = 1.01**12 - 1


def _bracket_tax(gain: float, cutoff: float) -> float:
    # Low rate up to the cutoff, high rate above it; a negative gain is
    # taxed (refunded) at the low rate.
    return RATE_LOW * min(gain, cutoff) + RATE_HIGH * max(gain - cutoff, 0.0)


def _one_time_investment(
    n_years: int,
    amount: float,
    financial_return_rate: float = 0.07,
    n_adults: int = 1,
    cutoff_growth_rate: float = 0.0,
) -> NetFinancialValues:
    # Invested at the start (index 0), nothing after.
    funds = np.zeros(12 * n_years + 1)
    funds[0] = amount
    return NetFinancialValues(
        n_years, financial_return_rate, funds, cutoff_growth_rate, n_adults
    )


def _monthly_gains(
    net_values: NetFinancialValues, financial_return_rate: float
) -> FloatArray:
    # Month m's gain is the monthly rate on the value at month m - 1
    # (ADR 0001); index 0 has no gain.
    monthly_rate = (1 + financial_return_rate) ** (1 / 12) - 1
    gains: FloatArray = np.concatenate(
        [[0.0], monthly_rate * net_values.values[:-1]]
    )
    return gains


def _yearly_sums(monthly: FloatArray) -> FloatArray:
    # Sum months 1-12, 13-24, ... (index 0 is the start).
    sums: FloatArray = monthly[1:].reshape(-1, 12).sum(axis=1)
    return sums


# --- Time points and values -------------------------------------------------


def test_values_are_monthly_from_year_0() -> None:
    # MonthlySequence: 12 * n_years + 1 points, 0 to n_years.
    net_values = _one_time_investment(n_years=2, amount=1e5)
    np.testing.assert_allclose(net_values.ts, np.arange(25) / 12)
    assert len(net_values.values) == 25


@pytest.mark.parametrize("length", [12 * 2, 12 * 2 + 2])
def test_monthly_funds_of_another_length_than_time_points_raise(
    length: int,
) -> None:
    # Two years have 12 * 2 + 1 = 25 time points; 24 and 26 are rejected.
    with pytest.raises(ValueError, match="Length of monthly_funds"):
        NetFinancialValues(2, 0.07, np.zeros(length), 0.0)


def test_value_at_start_is_the_cash_left_at_start() -> None:
    net_values = _one_time_investment(n_years=1, amount=123_456.0)
    assert net_values.values[0] == pytest.approx(123_456.0)


def test_months_funds_are_added_after_that_months_return() -> None:
    # 1,000 arrives in month 1 and earns nothing that month. In month 2 it
    # earns 1 % = 10, of which 27 % = 2.70 is withheld: 1,007.30.
    funds = np.zeros(12 + 1)
    funds[1] = 1000.0
    net_values = NetFinancialValues(1, ONE_PERCENT_A_MONTH, funds, 0.0)
    assert net_values.values[1] == pytest.approx(1000.0)
    assert net_values.values[2] == pytest.approx(1007.3)


def test_each_month_value_grows_by_return_less_tax_plus_funds() -> None:
    # Uneven funds, large enough to cross the cutoff in each year.
    rng = np.random.default_rng(0)
    funds = rng.uniform(0.0, 50_000.0, 12 * 2 + 1)
    funds[0] = 1e6
    net_values = NetFinancialValues(2, 0.07, funds, 0.0)
    gains = _monthly_gains(net_values, 0.07)
    expected = (
        net_values.values[:-1] + gains[1:] - net_values.taxes[1:] + funds[1:]
    )
    np.testing.assert_allclose(net_values.values[1:], expected)


def test_zero_return_rate_gives_no_returns_and_no_taxes() -> None:
    funds = np.full(12 * 2 + 1, 1000.0)
    net_values = NetFinancialValues(2, 0.0, funds, 0.0)
    np.testing.assert_allclose(net_values.values, np.cumsum(funds))
    np.testing.assert_allclose(net_values.taxes, 0.0)


def test_financial_return_rate_is_an_effective_annual_rate(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Without tax, 1M at 7 % a year is worth 1M * 1.07 ** (m / 12) after
    # m months: 1.07M after one year, 1.1449M after two.
    monkeypatch.setattr(tax, "EQUITY_TAX_RATE_LOW", 0.0)
    monkeypatch.setattr(tax, "EQUITY_TAX_RATE_HIGH", 0.0)
    net_values = _one_time_investment(n_years=2, amount=1e6)
    expected = 1e6 * 1.07 ** (np.arange(12 * 2 + 1) / 12)
    np.testing.assert_allclose(net_values.values, expected)


# --- Equity tax -------------------------------------------------------------


def test_taxes_have_one_value_per_time_point_and_none_at_start() -> None:
    # taxes: one value per time point (2 years: 25), 0 at index 0, even
    # though the start value is large and later months are taxed.
    net_values = _one_time_investment(n_years=2, amount=1e6)
    assert len(net_values.taxes) == 12 * 2 + 1
    assert net_values.taxes[0] == pytest.approx(0.0)
    assert np.all(net_values.taxes[1:] > 0.0)


def test_tax_below_cutoff_is_withheld_monthly_and_stops_compounding() -> None:
    # 100,000 at 1 % a month gains about 12,500 in year 1 and 13,600 in
    # year 2, below the cutoff. Withholding 27 % of each month's gain
    # leaves 0.73 % a month to compound: 100,000 * 1.0073 ** m.
    net_values = _one_time_investment(
        n_years=2, amount=1e5, financial_return_rate=ONE_PERCENT_A_MONTH
    )
    expected = 1e5 * 1.0073 ** np.arange(12 * 2 + 1)
    np.testing.assert_allclose(net_values.values, expected)


def test_tax_withheld_so_far_is_bracket_tax_on_years_gain_so_far() -> None:
    # 1.5M at 7 % gains about 100,000 a year, so one adult's cutoff
    # (79,400) is crossed within each year. The bracket resets each year:
    # year 2 is taxed on its own gain, from the low rate again.
    net_values = _one_time_investment(n_years=2, amount=1.5e6)
    gains = _monthly_gains(net_values, 0.07)
    for year in range(2):
        months = slice(12 * year + 1, 12 * year + 13)
        gain_so_far = np.cumsum(gains[months])
        tax_so_far = np.cumsum(net_values.taxes[months])
        expected = [_bracket_tax(g, CUTOFF) for g in gain_so_far]
        np.testing.assert_allclose(tax_so_far, expected)
    assert gain_so_far[-1] > CUTOFF  # The high rate was reached.


def test_two_adults_double_the_cutoff() -> None:
    # 3M at 7 % gains about 190,000 in year 1, above two adults' cutoff
    # of 2 * 79,400 = 158,800: 0.27 * 158,800 + 0.42 * (gain - 158,800).
    net_values = _one_time_investment(n_years=1, amount=3e6, n_adults=2)
    year_gain = _monthly_gains(net_values, 0.07).sum()
    assert year_gain > 2 * CUTOFF
    assert net_values.taxes.sum() == pytest.approx(
        _bracket_tax(year_gain, 2 * CUTOFF)
    )


def test_cutoff_grows_yearly_from_the_base_in_the_first_year() -> None:
    # NetFinancialValues: "The cutoff is per adult, at its base value in
    # year 1 and indexed by `equity_tax_cutoff_growth_rate` once a year
    # after that." indexation: year 0 is the first simulated year. At 3 %
    # a year, the cutoff is 79,400 in year 1 and 79,400 * 1.03 = 81,782 in
    # year 2; both years' gains (about 100,000) are above it.
    net_values = _one_time_investment(
        n_years=2, amount=1.5e6, cutoff_growth_rate=0.03
    )
    year_gains = _yearly_sums(_monthly_gains(net_values, 0.07))
    year_taxes = _yearly_sums(net_values.taxes)
    cutoffs = [79_400.0, 81_782.0]
    assert np.all(year_gains > cutoffs)
    expected = [_bracket_tax(g, c) for g, c in zip(year_gains, cutoffs)]
    np.testing.assert_allclose(year_taxes, expected)


def test_loss_gives_tax_back_at_the_low_rate() -> None:
    # ADR 0002: losses are refunded at the low rate (ring-fencing of
    # losses on listed shares, ABL § 13 A, is not modeled). At -10 % a
    # year, each month's loss is refunded at 27 %, so 73 % of it remains:
    # 100,000 * (1 + 0.73 * (0.9 ** (1 / 12) - 1)) ** 12 after one year.
    # The year's loss is that decline / 0.73, and the refund 27 % of it.
    net_values = _one_time_investment(
        n_years=1, amount=1e5, financial_return_rate=-0.1
    )
    end_value = 1e5 * (1 + 0.73 * (0.9 ** (1 / 12) - 1)) ** 12
    year_loss = (end_value - 1e5) / 0.73
    assert net_values.values[-1] == pytest.approx(end_value)
    assert np.all(net_values.taxes[1:] < 0.0)
    assert net_values.taxes.sum() == pytest.approx(RATE_LOW * year_loss)
