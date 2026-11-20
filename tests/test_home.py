import numpy as np
import pytest

from dk_home_financing import tax
from dk_home_financing.home import HomeTaxes, HomeValues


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
    home_values = HomeValues(
        n_years=30, home_price=1e7, home_appreciation_rate=0.07
    )
    np.testing.assert_allclose(home_values.ts, np.arange(31))


def test_home_appreciation_rate_is_an_effective_annual_rate() -> None:
    home_values = HomeValues(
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
    home_values = HomeValues(
        n_years=2, home_price=home_price, home_appreciation_rate=0.0
    )
    home_taxes = HomeTaxes(2, home_values, 0.0)
    expected_monthly = _yearly_home_tax(home_price) / 12
    assert home_taxes.values[0] == pytest.approx(0.0)
    np.testing.assert_allclose(home_taxes.values[1:], expected_monthly)


def test_home_taxes_follow_the_home_value_at_year_end() -> None:
    home_values = HomeValues(
        n_years=2, home_price=1e7, home_appreciation_rate=0.07
    )
    home_taxes = HomeTaxes(2, home_values, 0.0)
    year_2 = home_taxes.values[13:25]
    np.testing.assert_allclose(
        year_2, _yearly_home_tax(home_values.values[2]) / 12
    )


def test_ejendomsvaerdiskat_cutoff_grows_with_national_home_prices() -> None:
    # Taxable property value 9.6M, above the cutoff. The local home value
    # stays fixed while the cutoff grows by 3 % a year from t = 0.
    home_values = HomeValues(
        n_years=2, home_price=1.5e7, home_appreciation_rate=0.0
    )
    home_taxes = HomeTaxes(2, home_values, 0.03)
    for year in [1, 2]:
        cutoff = 9_007_000 * 1.03**year
        months = home_taxes.values[12 * year - 11 : 12 * year + 1]
        np.testing.assert_allclose(
            months, _yearly_home_tax(1.5e7, cutoff) / 12
        )
