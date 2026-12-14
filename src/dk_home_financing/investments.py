"""Investments of the monthly funds, after the tax on equity gains."""

import numpy as np

from . import tax
from .indexation import index_amounts
from .sequences import MonthlySequence
from .typing_aliases import FloatArray


class NetFinancialValues(MonthlySequence):
    """The invested funds' value each month, after the equity tax.

    Each month's `monthly_funds` (index 0: the cash left at the start)
    are added after that month's return. `monthly_funds` has one value
    per time point, `12 * n_years + 1`; another length raises ValueError.
    The tax on the year's gains is withheld month by month (ADR 0002).
    The cutoff is per adult, at its base value in year 1 and indexed by
    `equity_tax_cutoff_growth_rate` once a year after that.
    """

    def __init__(
        self,
        n_years: int,
        financial_return_rate: float,
        monthly_funds: FloatArray,
        equity_tax_cutoff_growth_rate: float,
        n_adults: int = 1,
    ) -> None:
        super().__init__(n_years)
        if len(monthly_funds) != len(self._ts):
            raise ValueError(
                "Length of monthly_funds must be 12 * n_years + 1"
            )
        # Simulated year 0 uses the base cutoff (like income, unlike the
        # ejendomsværdiskat cutoff, which follows the home values' time
        # points).
        self._equity_tax_cutoff_vals = index_amounts(
            n_adults * tax.EQUITY_TAX_CUTOFF,
            equity_tax_cutoff_growth_rate,
            n_years,
        )
        self._monthly_return_rate = (1 + financial_return_rate) ** (1 / 12) - 1
        self._monthly_funds = monthly_funds
        self._taxes = np.zeros_like(monthly_funds)
        self._values = self._calc_values()

    @property
    def taxes(self) -> FloatArray:
        """The equity tax withheld each month; a loss gives it back.

        One value per time point, 0 at index 0.
        """
        return self._taxes

    def _calc_yearly_tax(self, yearly_gain: float, year: int) -> float:
        yearly_tax = tax.calc_bracket_taxes(
            cutoff=float(self._equity_tax_cutoff_vals[year]),
            low_rate=tax.EQUITY_TAX_RATE_LOW,
            high_rate=tax.EQUITY_TAX_RATE_HIGH,
            taxable_values=np.array([yearly_gain]),
        )
        return float(yearly_tax[0])

    def _calc_values(self) -> FloatArray:
        # Month by month: the value grows, the tax on the year's gain so
        # far is withheld as it accrues (so it stops compounding), and the
        # month's funds are added. The bracket resets each year.
        values = np.zeros_like(self._monthly_funds)
        values[0] = self._monthly_funds[0]
        yearly_gain = 0.0
        yearly_tax = 0.0
        for month in range(1, len(values)):
            if (month - 1) % 12 == 0:
                yearly_gain = 0.0
                yearly_tax = 0.0
            gain = self._monthly_return_rate * values[month - 1]
            yearly_gain += gain
            new_yearly_tax = self._calc_yearly_tax(
                yearly_gain, (month - 1) // 12
            )
            self._taxes[month] = new_yearly_tax - yearly_tax
            yearly_tax = new_yearly_tax
            values[month] = (
                values[month - 1]
                + gain
                - self._taxes[month]
                + self._monthly_funds[month]
            )
        return values
