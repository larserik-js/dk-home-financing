"""The household's monthly cash flow: income, expenses, loan payments,
home taxes and the interest deduction. What is left is invested.
"""

from . import tax
from .amortization import PaymentSchedule
from .home import HomeTaxes
from .indexation import index_amounts
from .sequences import MonthlySequence
from .typing_aliases import FloatArray


class IndexedMonthlyAmounts(MonthlySequence):
    """A monthly amount (e.g. income) that is indexed once a year.

    Assumes that the amount grows by a constant `growth_rate`, with one
    step at the start of each simulated year (flat within a year): year
    k (1 to n_years) is months 12 * (k - 1) + 1 to 12 * k, each at
    `init_monthly_amount * (1 + growth_rate) ** (k - 1)`. Index 0 holds
    the initial conditions, so it has no amount.
    """

    def __init__(
        self,
        n_years: int,
        init_monthly_amount: float,
        growth_rate: float,
    ) -> None:
        super().__init__(n_years)
        self._n_years = n_years
        self._init_monthly_amount = init_monthly_amount
        self._growth_rate = growth_rate
        self._values = self._calc_values()

    def _calc_values(self) -> FloatArray:
        yearly_vals = 12 * index_amounts(
            self._init_monthly_amount, self._growth_rate, self._n_years
        )
        return self._yearly_to_monthly(self._prepend_zero(yearly_vals))


class MonthlyFunds(MonthlySequence):
    """The money left to invest each month; negative is a shortfall.

    Net income minus living expenses, loan payments and home taxes, plus
    the interest deduction. Index 0 holds `cash_after_loan`. Year k's
    deduction is computed on that year's interest (months 12 * (k - 1) + 1
    to 12 * k) and paid in 12 equal parts over the same months. The
    deduction's cutoff is per adult (ADR 0003).
    """

    def __init__(
        self,
        n_years: int,
        net_income: IndexedMonthlyAmounts,
        living_expenses: IndexedMonthlyAmounts,
        payment_schedule: PaymentSchedule,
        cash_after_loan: float,
        home_taxes: HomeTaxes,
        n_adults: int = 1,
    ) -> None:
        super().__init__(n_years)
        self._n_years = n_years
        self._n_adults = n_adults
        # Both are zero at index 0 (the initial conditions); the first
        # month's income and expenses come at index 1, like the first
        # payment.
        self._debt_service_capacity_vals = (
            net_income.values - living_expenses.values
        )
        self._payment_schedule = payment_schedule
        self._interest_deduction_vals = self._calc_interest_deduction_vals()
        self._cash_after_loan = cash_after_loan
        self._taxes = home_taxes.values
        self._values = self._calc_values()

    def _calc_interest_deduction_vals(self) -> FloatArray:
        # The limit applies to the year's interest; the deduction is spread
        # evenly over the year, as in the forskudsopgørelse.
        interest_vals = self._payment_schedule["interest_values"]
        yearly_interest_vals = self._monthly_to_yearly(interest_vals)
        yearly_deduction_vals = tax.calc_bracket_taxes(
            cutoff=self._n_adults * tax.INTEREST_DEDUCTION_CUTOFF,
            low_rate=tax.INTEREST_DEDUCTION_RATE_BELOW_CUTOFF,
            high_rate=tax.INTEREST_DEDUCTION_RATE_ABOVE_CUTOFF,
            taxable_values=yearly_interest_vals,
        )
        deduction_vals = self._yearly_to_monthly(yearly_deduction_vals)
        return deduction_vals

    def _calc_values(self) -> FloatArray:
        residual_income_vals = (
            self._debt_service_capacity_vals
            + self._interest_deduction_vals
            - self._payment_schedule["total_values"]
            - self._taxes
        )
        residual_income_vals[0] += self._cash_after_loan
        return residual_income_vals
