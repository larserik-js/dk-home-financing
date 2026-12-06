"""One scenario: the parts wired together from a `Config`.

`calc_results` takes the loan, pays the down payment and fees from the
initial cash, invests the rest, and then each month invests what is left
of the income. The net worth is the home value plus the investments,
minus the remaining loan.
"""

from dataclasses import dataclass

import numpy as np

from .amortization import AmortizedLoan
from .cashflow import IndexedMonthlyAmounts, MonthlyFunds
from .config import Config
from .home import HomeTaxes, HomeValues
from .investments import NetFinancialValues
from .realkredit import RealkreditLoan
from .sequences import TotalValues
from .typing_aliases import FloatArray


def _calc_cash_after_loan(
    init_cash: float, realkredit_loan: RealkreditLoan
) -> float:
    cash_after_loan = (
        init_cash - realkredit_loan.down_payment - realkredit_loan.fees
    )
    return cash_after_loan


@dataclass
class Results:
    """A scenario's time series and key figures.

    The monthly sequences have `12 * n_years + 1` values, the yearly ones
    `n_years + 1`; index 0 is the start, when the loan is taken.
    """

    home_values: HomeValues
    realkredit_loan: RealkreditLoan
    amortized_loan: AmortizedLoan
    monthly_funds: MonthlyFunds
    net_investment_values: NetFinancialValues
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
        """Net worth at the end of the last simulated year."""
        return float(self.total_values.values[-1])


def _first_shortfall_month(monthly_funds: FloatArray) -> int | None:
    """Return the index of the first negative month, or None if none is."""
    shortfall_months = np.flatnonzero(monthly_funds < 0.0)
    if shortfall_months.size == 0:
        return None
    return int(shortfall_months[0])


def calc_results(cfg: Config) -> Results | None:
    """Calculate the scenario of `cfg`.

    Return None if the cash does not cover the down payment and fees.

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
    net_investment_values = NetFinancialValues(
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
