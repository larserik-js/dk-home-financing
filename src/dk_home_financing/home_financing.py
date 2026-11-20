from dataclasses import dataclass

import numpy as np

from .amortization import AmortizedLoan
from .cashflow import IndexedMonthlyAmounts, MonthlyFunds
from .config import Config
from .home import HomeTaxes, HomeValues
from .realkredit import RealkreditLoan
from .sequences import (
    MonthlySequence,
    TotalValues,
)
from . import tax
from .indexation import index_amounts
from .typing_aliases import FloatArray


def _calc_cash_after_loan(
    init_cash: float, realkredit_loan: RealkreditLoan
) -> float:
    cash_after_loan = (
        init_cash - realkredit_loan.down_payment - realkredit_loan.fees
    )
    return cash_after_loan


class _NetFinancialValues(MonthlySequence):
    def __init__(
        self,
        n_years: int,
        financial_return_rate: float,
        monthly_funds: FloatArray,
        equity_tax_cutoff_growth_rate: float,
        n_adults: int = 1,
    ) -> None:
        super().__init__(n_years)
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


@dataclass
class Results:
    home_values: HomeValues
    realkredit_loan: RealkreditLoan
    amortized_loan: AmortizedLoan
    monthly_funds: MonthlyFunds
    net_investment_values: _NetFinancialValues
    total_values: TotalValues
    # The first month whose funds are negative (an index into the monthly
    # sequences), or None. Shortfalls are subtracted from the investments
    # as they are, so values from that month on are rough: withdrawals
    # are not taxed, and a negative investment value grows like a loan at
    # the financial return rate.
    first_shortfall_month: int | None

    @property
    def init_investment(self) -> float:
        """Cash invested at the start, after the loan and its fees."""
        return float(self.monthly_funds.values[0])

    @property
    def first_monthly_payment(self) -> float:
        """Loan payment in the first month (index 0 is the start).

        It rises after an interest-only period.
        """
        return float(self.amortized_loan.payment_schedule["total_values"][1])

    @property
    def final_net_worth(self) -> float:
        return float(self.total_values.values[-1])


def _first_shortfall_month(monthly_funds: FloatArray) -> int | None:
    shortfall_months = np.flatnonzero(monthly_funds < 0.0)
    if shortfall_months.size == 0:
        return None
    return int(shortfall_months[0])


def calc_results(cfg: Config) -> Results | None:
    """Return None if the cash does not cover the down payment and fees.

    Monthly shortfalls later on do not stop the calculation; see
    `Results.first_shortfall_month`.
    """
    realkredit_loan = RealkreditLoan(
        cfg.loan_amount, cfg.home_price, cfg.loan_interest_rate
    )
    amortized_loan = AmortizedLoan(
        realkredit_loan.init_principal,
        realkredit_loan.interest_rate_with_bidrag,
        # The loan runs for the whole simulation for now.
        loan_duration=cfg.n_years,
        n_interest_only_years=cfg.interest_only_years,
    )
    cash_after_loan = _calc_cash_after_loan(cfg.init_cash, realkredit_loan)

    if cash_after_loan < 0.0:
        return None

    home_values = HomeValues(
        cfg.n_years, cfg.home_price, cfg.home_appreciation_rate
    )
    home_taxes = HomeTaxes(
        cfg.n_years, home_values, cfg.national_home_price_growth_rate
    )

    net_income = IndexedMonthlyAmounts(
        cfg.n_years, cfg.init_net_monthly_income, cfg.wage_growth_rate
    )
    living_expenses = IndexedMonthlyAmounts(
        cfg.n_years, cfg.init_monthly_living_expenses, cfg.inflation_rate
    )
    monthly_funds = MonthlyFunds(
        cfg.n_years,
        net_income,
        living_expenses,
        amortized_loan.payment_schedule,
        cash_after_loan,
        home_taxes,
        cfg.n_adults,
    )
    net_investment_values = _NetFinancialValues(
        cfg.n_years,
        cfg.financial_return_rate,
        monthly_funds.values,
        cfg.equity_tax_cutoff_growth_rate,
        cfg.n_adults,
    )

    point_sequences = [home_values, net_investment_values, amortized_loan]
    total_values = TotalValues(point_sequences)

    results = Results(
        home_values=home_values,
        realkredit_loan=realkredit_loan,
        amortized_loan=amortized_loan,
        monthly_funds=monthly_funds,
        net_investment_values=net_investment_values,
        total_values=total_values,
        first_shortfall_month=_first_shortfall_month(monthly_funds.values),
    )

    return results
