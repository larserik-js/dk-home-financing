"""The home: its value over time and the taxes on it."""

from . import tax
from .indexation import index_amounts
from .sequences import MonthlySequence, YearlySequence
from .typing_aliases import FloatArray


class HomeValues(YearlySequence):
    """The home's value each year, `home_price` at t = 0.

    It grows at the effective annual `home_appreciation_rate` (ADR 0001).
    """

    def __init__(
        self, n_years: int, home_price: float, home_appreciation_rate: float
    ) -> None:
        super().__init__(n_years)
        self._home_price = home_price
        self._home_appreciation_rate = home_appreciation_rate
        self._values = self._calc_values()

    def _calc_values(self) -> FloatArray:
        home_values = (
            self._home_price * (1 + self._home_appreciation_rate) ** self._ts
        )
        return home_values


class HomeTaxes(MonthlySequence):
    """Monthly ejendomsværdiskat and grundskyld, as positive amounts.

    Year k is taxed on the home value at its end, t = k, in 12 equal
    payments in months 12 * (k - 1) + 1 to 12 * k, that is at t in
    (k - 1, k]; t = 0 holds 0. The ejendomsværdiskat cutoff of year k is
    the base cutoff grown with national home prices to t = k.
    Assumed, without a source: the public assessment is 80 % of the
    home value and the land value 60 % of the assessment. Both are taxed
    on 80 % of their value: forsigtighedsprincippet's 20 % reduction
    (lov nr. 278 af 2018,
    https://www.retsinformation.dk/eli/lta/2018/278).
    """

    def __init__(
        self,
        n_years: int,
        home_values: HomeValues,
        national_home_price_growth_rate: float,
    ) -> None:
        super().__init__(n_years)
        self._home_vals = home_values.values
        # Same time points as the home values: the base cutoff is the
        # value at t = 0, and year k is taxed with the cutoff at its end.
        self._ejendomsvaerdiskat_cutoff_vals = index_amounts(
            tax.EJENDOMSVAERDISKAT_CUTOFF,
            national_home_price_growth_rate,
            n_years + 1,
        )
        self._public_assessment_vals = self._get_public_assessment_vals()
        self._land_vals = self._get_land_vals()
        self._carefulness_rate = 0.8
        self._taxable_property_vals = self._calc_taxable_property_vals()
        self._taxable_land_vals = self._calc_taxable_ground_vals()
        self._values = self._calc_values()

    def _get_public_assessment_vals(self) -> FloatArray:
        # Crude estimate
        public_assessment_vals = 0.8 * self._home_vals
        return public_assessment_vals

    def _get_land_vals(self) -> FloatArray:
        # Crude estimate
        land_vals = 0.6 * self._public_assessment_vals
        return land_vals

    def _calc_taxable_property_vals(self) -> FloatArray:
        taxable_property_vals = (
            self._carefulness_rate * self._public_assessment_vals
        )
        return taxable_property_vals

    def _calc_taxable_ground_vals(self) -> FloatArray:
        taxable_ground_vals = self._carefulness_rate * self._land_vals
        return taxable_ground_vals

    def _calc_values(self) -> FloatArray:
        property_value_taxes = tax.calc_bracket_taxes(
            cutoff=self._ejendomsvaerdiskat_cutoff_vals,
            low_rate=tax.EJENDOMSVAERDISKAT_LOW,
            high_rate=tax.EJENDOMSVAERDISKAT_HIGH,
            taxable_values=self._taxable_property_vals,
        )
        land_value_taxes = tax.GRUNDSKYLD * self._taxable_land_vals
        yearly_taxes = property_value_taxes + land_value_taxes
        monthly_taxes = self._yearly_to_monthly(yearly_taxes)
        return monthly_taxes
