import numpy as np
import pytest

from dk_home_financing import tax
from dk_home_financing.home import HomeTaxes, HomeValues

# HomeTaxes docstring: the public assessment is 80 % of the home value and
# the land value 60 % of that; both are taxed on 80 %
# (forsigtighedsprincippet).
PROPERTY_SHARE = 0.8 * 0.8  # Taxable property value / home value
LAND_SHARE = 0.8 * 0.6 * 0.8  # Taxable land value / home value


def _yearly_home_tax(
    home_value: float, cutoff: float = tax.EJENDOMSVAERDISKAT_CUTOFF
) -> float:
    # Ejendomsværdiskat: low rate up to the cutoff, high rate above it.
    # Grundskyld: one rate on the whole taxable land value.
    taxable_property = PROPERTY_SHARE * home_value
    taxable_land = LAND_SHARE * home_value
    property_tax = tax.EJENDOMSVAERDISKAT_LOW * min(
        taxable_property, cutoff
    ) + tax.EJENDOMSVAERDISKAT_HIGH * max(taxable_property - cutoff, 0.0)
    land_tax = tax.GRUNDSKYLD * taxable_land
    return property_tax + land_tax


def _one_year_of_taxes(home_price: float) -> float:
    # One year at a fixed home value: the 12 payments sum to the yearly
    # tax, wherever in the year they fall.
    home_values = HomeValues(
        n_years=1, home_price=home_price, home_appreciation_rate=0.0
    )
    home_taxes = HomeTaxes(
        n_years=1,
        home_values=home_values,
        national_home_price_growth_rate=0.0,
    )
    return float(home_taxes.values.sum())


# HomeValues


def test_home_values_are_yearly() -> None:
    # YearlySequence: n_years + 1 points, 0 to n_years.
    home_values = HomeValues(
        n_years=30, home_price=1e7, home_appreciation_rate=0.07
    )
    np.testing.assert_allclose(home_values.ts, np.arange(31))


@pytest.mark.parametrize("home_appreciation_rate", [-0.02, 0.0, 0.07])
def test_home_appreciation_rate_is_an_effective_annual_rate(
    home_appreciation_rate: float,
) -> None:
    # Config.home_appreciation_rate is effective annual (ADR 0001): the
    # value at year t is home_price * (1 + r) ** t, the price at t = 0.
    home_values = HomeValues(
        n_years=2,
        home_price=1e7,
        home_appreciation_rate=home_appreciation_rate,
    )
    np.testing.assert_allclose(
        home_values.values, 1e7 * (1 + home_appreciation_rate) ** np.arange(3)
    )


# HomeTaxes: time points and sign


def test_home_taxes_are_monthly() -> None:
    # MonthlySequence: 12 * n_years + 1 points, 0 to n_years.
    home_values = HomeValues(
        n_years=2, home_price=1e7, home_appreciation_rate=0.07
    )
    home_taxes = HomeTaxes(
        n_years=2,
        home_values=home_values,
        national_home_price_growth_rate=0.03,
    )
    np.testing.assert_allclose(home_taxes.ts, np.arange(25) / 12)


def test_home_taxes_are_positive_amounts() -> None:
    home_values = HomeValues(
        n_years=2, home_price=1.5e7, home_appreciation_rate=0.07
    )
    home_taxes = HomeTaxes(
        n_years=2,
        home_values=home_values,
        national_home_price_growth_rate=0.03,
    )
    assert np.all(home_taxes.values >= 0.0)
    assert home_taxes.values.sum() > 0.0


# HomeTaxes: ejendomsværdiskat and grundskyld of one year


def test_below_the_cutoff_ejendomsvaerdiskat_is_at_the_low_rate() -> None:
    # Home value 10M: taxable property 0.64 * 10M = 6.4M (below the
    # cutoff), taxable land 0.384 * 10M = 3.84M.
    expected = tax.EJENDOMSVAERDISKAT_LOW * 6.4e6 + tax.GRUNDSKYLD * 3.84e6
    assert _one_year_of_taxes(1e7) == pytest.approx(expected)


def test_at_the_cutoff_ejendomsvaerdiskat_is_all_at_the_low_rate() -> None:
    # Home value cutoff / 0.64: the taxable property value is exactly the
    # cutoff, and the taxable land value is 0.384 / 0.64 = 0.6 of it.
    cutoff = tax.EJENDOMSVAERDISKAT_CUTOFF
    expected = (
        tax.EJENDOMSVAERDISKAT_LOW * cutoff + tax.GRUNDSKYLD * 0.6 * cutoff
    )
    assert _one_year_of_taxes(cutoff / PROPERTY_SHARE) == pytest.approx(
        expected
    )


def test_above_the_cutoff_only_the_excess_is_at_the_high_rate() -> None:
    # Home value 15M: taxable property 0.64 * 15M = 9.6M, of which
    # 9.6M - cutoff is above it; taxable land 0.384 * 15M = 5.76M.
    cutoff = tax.EJENDOMSVAERDISKAT_CUTOFF
    expected = (
        tax.EJENDOMSVAERDISKAT_LOW * cutoff
        + tax.EJENDOMSVAERDISKAT_HIGH * (9.6e6 - cutoff)
        + tax.GRUNDSKYLD * 5.76e6
    )
    assert _one_year_of_taxes(1.5e7) == pytest.approx(expected)


# HomeTaxes: over several years


def test_each_year_is_taxed_on_the_home_value_at_its_end() -> None:
    # Home values 10M, 10.7M, 11.449M at t = 0, 1, 2. Years 1 and 2 are
    # taxed on the values at t = 1 and t = 2, not on the one at t = 0, so
    # the payments over both years sum to the yearly taxes of those two.
    home_values = HomeValues(
        n_years=2, home_price=1e7, home_appreciation_rate=0.07
    )
    home_taxes = HomeTaxes(
        n_years=2,
        home_values=home_values,
        national_home_price_growth_rate=0.0,
    )
    expected = _yearly_home_tax(1.07e7) + _yearly_home_tax(1.1449e7)
    assert home_taxes.values.sum() == pytest.approx(expected)


def test_national_home_prices_do_not_matter_below_the_cutoff() -> None:
    # Home value 10M: taxable property 6.4M, below the cutoff at any
    # national growth rate >= 0, so only the low rate applies.
    home_values = HomeValues(
        n_years=2, home_price=1e7, home_appreciation_rate=0.0
    )
    flat = HomeTaxes(
        n_years=2,
        home_values=home_values,
        national_home_price_growth_rate=0.0,
    )
    growing = HomeTaxes(
        n_years=2,
        home_values=home_values,
        national_home_price_growth_rate=0.05,
    )
    np.testing.assert_allclose(growing.values, flat.values)


# The three tests below also depend on unspecified details, which the
# HomeTaxes docstring does not state yet: the zero at t = 0, the months
# 12 * (k - 1) + 1 to 12 * k that hold year k's payments, and the cutoff
# that year k uses. Each is replaced once the docstring states them.


def test_home_taxes_are_spread_evenly_over_the_year() -> None:
    # Spec missing: the 0 at t = 0 and the placement of the payments.
    # At a fixed home value of 10M, every month pays 1/12 of the yearly
    # tax.
    home_values = HomeValues(
        n_years=2, home_price=1e7, home_appreciation_rate=0.0
    )
    home_taxes = HomeTaxes(
        n_years=2,
        home_values=home_values,
        national_home_price_growth_rate=0.0,
    )
    assert home_taxes.values[0] == pytest.approx(0.0)
    np.testing.assert_allclose(
        home_taxes.values[1:], _yearly_home_tax(1e7) / 12
    )


def test_home_taxes_follow_the_home_value_at_year_end() -> None:
    # Spec missing: year 2's payments are months 13 to 24. They are
    # 1/12 of the yearly tax on the value at t = 2, 10M * 1.07 ** 2.
    home_values = HomeValues(
        n_years=2, home_price=1e7, home_appreciation_rate=0.07
    )
    home_taxes = HomeTaxes(
        n_years=2,
        home_values=home_values,
        national_home_price_growth_rate=0.0,
    )
    np.testing.assert_allclose(
        home_taxes.values[13:25], _yearly_home_tax(1.1449e7) / 12
    )


def test_ejendomsvaerdiskat_cutoff_grows_with_national_home_prices() -> None:
    # Spec missing: year k uses the cutoff at t = k,
    # cutoff * 1.03 ** k (Config: grows once a year with national home
    # prices). The home value stays at 15M (taxable property 9.6M, above
    # the cutoff) while the cutoff grows.
    home_values = HomeValues(
        n_years=2, home_price=1.5e7, home_appreciation_rate=0.0
    )
    home_taxes = HomeTaxes(
        n_years=2,
        home_values=home_values,
        national_home_price_growth_rate=0.03,
    )
    for year in [1, 2]:
        cutoff = tax.EJENDOMSVAERDISKAT_CUTOFF * 1.03**year
        months = home_taxes.values[12 * year - 11 : 12 * year + 1]
        np.testing.assert_allclose(
            months, _yearly_home_tax(1.5e7, cutoff) / 12
        )
