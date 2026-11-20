import numpy as np
import pytest

from dk_home_financing import home_financing, tax
from dk_home_financing.amortization import PaymentSchedule
from dk_home_financing.config import Config
from dk_home_financing.home_financing import calc_results
from dk_home_financing.typing_aliases import FloatArray


def _yearly_home_tax(home_value: float, cutoff: float = 9_007_000) -> float:
    # Public assessment ≈ 80 % of the home value, land ≈ 60 % of the
    # assessment, and both are taxed on 80 % ("forsigtighedsprincippet").
    taxable_property = 0.8 * 0.8 * home_value
    taxable_land = 0.8 * 0.6 * 0.8 * home_value
    property_tax = tax.EJENDOMSVAERDISKAT_LOW * min(
        taxable_property, cutoff
    ) + tax.EJENDOMSVAERDISKAT_HIGH * max(taxable_property - cutoff, 0.0)
    land_tax = tax.GRUNDSKYLD * taxable_land
    return property_tax + land_tax


# --- Home values ------------------------------------------------------------


def test_home_values_are_yearly() -> None:
    home_values = home_financing._HomeValues(
        n_years=30, home_price=1e7, home_appreciation_rate=0.07
    )
    np.testing.assert_allclose(home_values.ts, np.arange(31))


def test_home_appreciation_rate_is_an_effective_annual_rate() -> None:
    home_values = home_financing._HomeValues(
        n_years=2, home_price=1e7, home_appreciation_rate=0.07
    )
    np.testing.assert_allclose(home_values.values, 1e7 * 1.07 ** np.arange(3))


# --- Home taxes -------------------------------------------------------------


@pytest.mark.parametrize(
    "home_price",
    [
        # Taxable property value 6.4M: only the low rate.
        1e7,
        # Taxable property value 9.6M: 0.593M above the 9.007M cutoff.
        1.5e7,
    ],
)
def test_home_taxes_are_spread_evenly_over_the_year(home_price: float) -> None:
    home_values = home_financing._HomeValues(
        n_years=2, home_price=home_price, home_appreciation_rate=0.0
    )
    home_taxes = home_financing._HomeTaxes(2, home_values, 0.0)
    expected_monthly = _yearly_home_tax(home_price) / 12
    assert home_taxes.values[0] == pytest.approx(0.0)
    np.testing.assert_allclose(home_taxes.values[1:], expected_monthly)


def test_home_taxes_follow_the_home_value_at_year_end() -> None:
    home_values = home_financing._HomeValues(
        n_years=2, home_price=1e7, home_appreciation_rate=0.07
    )
    home_taxes = home_financing._HomeTaxes(2, home_values, 0.0)
    year_2 = home_taxes.values[13:25]
    np.testing.assert_allclose(
        year_2, _yearly_home_tax(home_values.values[2]) / 12
    )


def test_ejendomsvaerdiskat_cutoff_grows_with_national_home_prices() -> None:
    # Taxable property value 9.6M, above the cutoff. The local home value
    # stays fixed while the cutoff grows by 3 % a year from t = 0.
    home_values = home_financing._HomeValues(
        n_years=2, home_price=1.5e7, home_appreciation_rate=0.0
    )
    home_taxes = home_financing._HomeTaxes(2, home_values, 0.03)
    for year in [1, 2]:
        cutoff = 9_007_000 * 1.03**year
        months = home_taxes.values[12 * year - 11 : 12 * year + 1]
        np.testing.assert_allclose(
            months, _yearly_home_tax(1.5e7, cutoff) / 12
        )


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


# --- Indexed monthly amounts ------------------------------------------------


def test_indexed_amounts_have_no_amount_at_index_0() -> None:
    amounts = home_financing._IndexedMonthlyAmounts(2, 50_000, 0.03)
    assert amounts.values[0] == pytest.approx(0.0)


def test_indexed_amounts_are_flat_within_the_first_year() -> None:
    amounts = home_financing._IndexedMonthlyAmounts(2, 50_000, 0.03)
    np.testing.assert_allclose(amounts.values[1:13], 50_000)


def test_indexed_amounts_grow_by_the_growth_rate_each_year() -> None:
    amounts = home_financing._IndexedMonthlyAmounts(2, 50_000, 0.03)
    np.testing.assert_allclose(amounts.values[13:25], 50_000 * 1.03)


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
    no_home = home_financing._HomeValues(1, 0.0, 0.0)
    monthly_funds = home_financing._MonthlyFunds(
        1,
        home_financing._IndexedMonthlyAmounts(1, 50_000, 0.0),
        home_financing._IndexedMonthlyAmounts(1, 20_000, 0.0),
        payment_schedule,
        0.0,
        home_financing._HomeTaxes(1, no_home, 0.0),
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


# --- Net investment values --------------------------------------------------


def test_no_returns_and_no_taxes_at_zero_return_rate() -> None:
    funds = np.full(12 * 2 + 1, 1000.0)
    net_values = home_financing._NetFinancialValues(2, 0.0, funds, 0.0)
    np.testing.assert_allclose(net_values.values, np.cumsum(funds))


def test_financial_return_rate_is_an_effective_annual_rate(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(tax, "EQUITY_TAX_RATE_LOW", 0.0)
    monkeypatch.setattr(tax, "EQUITY_TAX_RATE_HIGH", 0.0)
    net_values = _one_time_investment(n_years=2)
    expected = 1e6 * 1.07 ** (np.arange(12 * 2 + 1) / 12)
    np.testing.assert_allclose(net_values.values, expected)


def _one_time_investment(
    n_years: int,
    n_adults: int = 1,
    amount: float = 1e6,
    cutoff_growth_rate: float = 0.0,
) -> home_financing._NetFinancialValues:
    # Invested in month 0 at 7 % a year, nothing after.
    funds = np.zeros(12 * n_years + 1)
    funds[0] = amount
    return home_financing._NetFinancialValues(
        n_years, 0.07, funds, cutoff_growth_rate, n_adults
    )


def test_net_values_never_fall_below_contributions() -> None:
    net_values = _one_time_investment(n_years=5)
    assert np.all(net_values.values[1:] > 1e6)


# The yearly gain on 1.5M (~104,000) is above one adult's cutoff, but
# below two.
@pytest.mark.parametrize("n_adults", [1, 2])
@pytest.mark.parametrize("cutoff_growth_rate", [0.0, 0.03])
def test_each_years_tax_is_bracket_tax_on_that_years_gain(
    n_adults: int, cutoff_growth_rate: float
) -> None:
    net_values = _one_time_investment(
        n_years=2,
        n_adults=n_adults,
        amount=1.5e6,
        cutoff_growth_rate=cutoff_growth_rate,
    )
    for year_end in (12, 24):
        year_start = year_end - 12
        # The first simulated year uses the base cutoff.
        cutoff = (
            n_adults
            * tax.EQUITY_TAX_CUTOFF
            * (1 + cutoff_growth_rate) ** (year_start // 12)
        )
        year_tax = net_values.taxes[year_start + 1 : year_end + 1].sum()
        year_gain = (
            net_values.values[year_end]
            - net_values.values[year_start]
            + year_tax
        )
        expected_tax = tax.calc_bracket_taxes(
            cutoff=cutoff,
            low_rate=tax.EQUITY_TAX_RATE_LOW,
            high_rate=tax.EQUITY_TAX_RATE_HIGH,
            taxable_values=np.array([year_gain]),
        )[0]
        assert year_tax == pytest.approx(expected_tax)


def test_two_adults_end_with_more_investments_than_one() -> None:
    one_adult = calc_results(Config(n_adults=1))
    two_adults = calc_results(Config(n_adults=2))
    assert one_adult is not None and two_adults is not None
    assert (
        two_adults.net_investment_values.values[-1]
        > one_adult.net_investment_values.values[-1]
    )


@pytest.mark.parametrize("n_adults", [0, 3])
def test_config_rejects_other_than_one_or_two_adults(n_adults: int) -> None:
    with pytest.raises(ValueError, match="n_adults"):
        Config(n_adults=n_adults)


def test_tax_is_withheld_monthly_and_stops_compounding(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # With a flat rate, withholding the tax on each month's gain leaves
    # the after-tax share of the gain to compound.
    monkeypatch.setattr(tax, "EQUITY_TAX_CUTOFF", np.inf)
    rate = tax.EQUITY_TAX_RATE_LOW
    net_values = _one_time_investment(n_years=2)
    monthly_net_growth = 1 + (1 - rate) * (1.07 ** (1 / 12) - 1)
    expected = 1e6 * monthly_net_growth ** np.arange(12 * 2 + 1)
    np.testing.assert_allclose(net_values.values, expected)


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
