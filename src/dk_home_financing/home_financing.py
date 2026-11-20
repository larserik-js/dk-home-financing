from dataclasses import dataclass
from typing import Literal, Self

import matplotlib.pyplot as plt
from matplotlib.axes import Axes
from matplotlib.figure import Figure
import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic.json_schema import JsonDict

from .amortization import AmortizedLoan, PaymentSchedule
from .sequences import (
    ContinuousSequence,
    MonthlySequence,
    YearlySequence,
    TotalValues,
    PointSequence,
)
from . import tax
from .indexation import index_amounts
from .typing_aliases import FloatArray


# Effective rates must stay above -100 %.
_RATE_FLOOR = -1.0

# Marks the fields that hold rates as fractions (0.03 = 3 %), so user
# interfaces can show and accept them in percent.
FRACTION: JsonDict = {"unit": "fraction"}


class Config(BaseModel):
    model_config = ConfigDict(extra="forbid")

    home_price: float = Field(1e7, gt=0, description="The home price")
    init_cash: float = Field(5_100_000.00, ge=0, description="Initial cash")
    init_net_monthly_income: float = Field(
        50_000, ge=0, description="Net monthly household income"
    )
    init_monthly_living_expenses: float = Field(
        20_000,
        ge=0,
        description="Monthly household spending, excluding mortgage payments"
        " and home taxes: the rådighedsbeløb (what banks require to be left"
        " after housing costs) plus any other non-housing fixed expenses"
        " (grows with inflation)",
    )
    wage_growth_rate: float = Field(
        0.03,
        gt=_RATE_FLOOR,
        json_schema_extra=FRACTION,
        description="The effective annual growth rate of net income, applied"
        " once a year. The default is an assumed long-run Danish nominal wage"
        " growth, not taken from a source",
    )
    inflation_rate: float = Field(
        0.02,
        gt=_RATE_FLOOR,
        json_schema_extra=FRACTION,
        description="The effective annual growth rate of living expenses,"
        " applied once a year. The default is an assumption anchored to the"
        " ECB's inflation target (the krone is pegged to the euro)",
    )
    loan_amount: float = Field(5e6, ge=0, description="The loan amount")
    n_years: int = Field(
        30,
        ge=1,
        description="Number of years simulated. The loan duration equals"
        " this for now",
    )
    interest_only_years: int = Field(
        0,
        ge=0,
        description="Number of interest-only years (fewer than the years"
        " simulated)",
    )
    loan_interest_rate: float = Field(
        0.04,
        ge=0,
        description="The nominal annual loan interest rate",
        json_schema_extra=FRACTION,
    )
    home_appreciation_rate: float = Field(
        0.07,
        gt=_RATE_FLOOR,
        json_schema_extra=FRACTION,
        description="The effective annual home appreciation rate",
    )
    equity_tax_cutoff_growth_rate: float = Field(
        0.03,
        gt=_RATE_FLOOR,
        json_schema_extra=FRACTION,
        description="The effective annual growth rate of the national equity"
        " tax cutoff (applied once a year). The default is an assumption, not"
        " taken from a source",
    )
    national_home_price_growth_rate: float = Field(
        0.03,
        gt=_RATE_FLOOR,
        json_schema_extra=FRACTION,
        description="The effective annual growth rate of national home"
        " prices, which the ejendomsværdiskat cutoff follows (applied once a"
        " year; the local home appreciation rate can differ). The default is"
        " an assumption, not taken from a source",
    )
    financial_return_rate: float = Field(
        0.07,
        gt=_RATE_FLOOR,
        json_schema_extra=FRACTION,
        description="The effective annual financial return rate",
    )
    n_adults: Literal[1, 2] = Field(
        2,
        description="Adults in the household (1 or 2); with 2, the equity tax"
        " cutoff and the interest deduction limit are doubled (assumes"
        " married, or investments and loan split evenly)",
    )

    @model_validator(mode="after")
    def _check_interest_only_years(self) -> Self:
        if self.interest_only_years >= self.n_years:
            raise ValueError(
                "the interest-only period must be shorter than the years"
                " simulated"
            )
        return self


class _RealkreditLoanFees:
    def __init__(self, nominal_loan_amount: float) -> None:
        self._nominal_loan_amount = nominal_loan_amount
        self._tinglysningsafgift = self._calc_tinglysningsafgift()
        self._ekspeditionsgebyr = 9000
        self._kurtage = self._calc_kurtage()
        self._kurssikring = self._calc_kurssikring()
        self._lawyer_fees = 8000
        self._tot_fees = self._calc_tot_fees()

    def _calc_tinglysningsafgift(self) -> float:
        # 2026 rates (Skattestyrelsen: the variable rate on pant i fast
        # ejendom fell from 1.45 % to 1.25 % on 1 January 2026; the fixed
        # fee is unchanged).
        fixed_fee = 1825
        variable_rate = 0.0125
        tinglysningsafgift = (
            fixed_fee + variable_rate * self._nominal_loan_amount
        )
        reduced_tinglysningsafgift = 0.25 * tinglysningsafgift
        return reduced_tinglysningsafgift

    def _calc_kurtage(self) -> float:
        kurtage = 0.0015 * self._nominal_loan_amount
        return kurtage

    def _calc_kurssikring(self) -> float:
        kurssikring = 0.005 * self._nominal_loan_amount
        return kurssikring

    def _calc_tot_fees(self) -> float:
        if not np.isclose(self._nominal_loan_amount, 0.0):
            tot_fees = (
                self._tinglysningsafgift
                + self._ekspeditionsgebyr
                + self._kurtage
                + self._kurssikring
                + self._lawyer_fees
            )
        else:
            tot_fees = 0.0
        return tot_fees

    @property
    def tot_fees(self) -> float:
        return self._tot_fees


class _RealkreditLoan:
    def __init__(
        self,
        loan_amount: float,
        home_price: float,
        nominal_interest_rate: float,
    ) -> None:
        self._nominal_loan_amount = loan_amount
        self._loan_to_value_ratio = loan_amount / home_price
        self._down_payment = home_price - self._nominal_loan_amount
        self._bidrag = self._calc_bidrag()
        self._kurstab = self._calc_kurstab()
        self._kursskaering = self._calc_kursskaering()
        self._expenses = self._calc_expenses()
        self._init_principal = self._calc_init_principal()
        self._fees = _RealkreditLoanFees(self._nominal_loan_amount).tot_fees
        self._nominal_interest_rate = nominal_interest_rate
        self._interest_rate_with_bidrag = (
            self._calc_interest_rate_with_bidrag()
        )

    def _calc_bracket_weights(self) -> FloatArray:
        brackets = np.array([0.4, 0.6, 0.8])
        if np.isclose(self._loan_to_value_ratio, 0.0):
            return np.zeros_like(brackets)
        diffs = np.diff(brackets, prepend=0.0)
        residuals = np.maximum(
            self._loan_to_value_ratio
            - np.array([0.0, brackets[0], brackets[1]]),
            0.0,
        )
        values = np.minimum(diffs, residuals)
        weights = values / self._loan_to_value_ratio
        return weights

    def _calc_bidrag(self) -> float:
        rates = np.array([0.0033, 0.008, 0.01])
        weights = self._calc_bracket_weights()
        bidrag = np.sum(weights * rates)
        return bidrag

    def _calc_interest_rate_with_bidrag(self) -> float:
        interest_rate_with_bidrag = self._nominal_interest_rate + self._bidrag
        return interest_rate_with_bidrag

    def _calc_kurstab(self) -> float:
        kurstab = 0.02 * self._nominal_loan_amount
        return kurstab

    def _calc_kursskaering(self) -> float:
        kursskaering = 0.0025 * self._nominal_loan_amount
        return kursskaering

    def _calc_expenses(self) -> float:
        expenses = self._kurstab + self._kursskaering
        return expenses

    def _calc_init_principal(self) -> float:
        return self._nominal_loan_amount + self._expenses

    @property
    def loan_to_value_ratio(self) -> float:
        return self._loan_to_value_ratio

    @property
    def down_payment(self) -> float:
        return self._down_payment

    @property
    def init_principal(self) -> float:
        return self._init_principal

    @property
    def fees(self) -> float:
        return self._fees

    @property
    def interest_rate_with_bidrag(self) -> float:
        return self._interest_rate_with_bidrag


def _calc_cash_after_loan(
    init_cash: float, realkredit_loan: _RealkreditLoan
) -> float:
    cash_after_loan = (
        init_cash - realkredit_loan.down_payment - realkredit_loan.fees
    )
    return cash_after_loan


class _HomeValues(YearlySequence):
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


class _HomeTaxes(MonthlySequence):
    def __init__(
        self,
        n_years: int,
        home_values: _HomeValues,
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


class _IndexedMonthlyAmounts(MonthlySequence):
    """A monthly amount (e.g. income) that is indexed once a year.

    Assumes that the amount grows by a constant `growth_rate`, with one
    step at the start of each simulated year (flat within a year). Index
    0 holds the initial conditions, so it has no amount.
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


class _MonthlyFunds(MonthlySequence):
    def __init__(
        self,
        n_years: int,
        net_income: _IndexedMonthlyAmounts,
        living_expenses: _IndexedMonthlyAmounts,
        payment_schedule: PaymentSchedule,
        cash_after_loan: float,
        home_taxes: _HomeTaxes,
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


class _Artist:
    label: str
    color: str

    def __init__(self, point_seq: PointSequence) -> None:
        self.point_seq = point_seq
        self.marker = self._get_marker()

    def _get_marker(self) -> str | None:
        if isinstance(self.point_seq, ContinuousSequence):
            marker = None
        elif isinstance(self.point_seq, MonthlySequence):
            marker = None
        elif isinstance(self.point_seq, YearlySequence):
            marker = "x"
        elif isinstance(self.point_seq, TotalValues):
            marker = None
        else:
            raise ValueError(f"point_seq of type {self.point_seq}")
        return marker


class _HomeValuesArtist(_Artist):
    def __init__(self, point_seq: PointSequence) -> None:
        super().__init__(point_seq)
        self.label = "Home value"
        self.color = "blue"


class _NetFinancialValuesArtist(_Artist):
    def __init__(self, point_seq: PointSequence) -> None:
        super().__init__(point_seq)
        self.label = "Net investment value"
        self.color = "red"


class _TotalValuesArtist(_Artist):
    def __init__(self, point_seq: PointSequence) -> None:
        super().__init__(point_seq)
        self.label = "Total value"
        self.color = "k"


class _LoanValuesArtist(_Artist):
    def __init__(self, point_seq: PointSequence) -> None:
        super().__init__(point_seq)
        self.label = "Loan value"
        self.color = "orange"


def _plot_and_annotate(ax: Axes, artist: _Artist) -> None:
    point_seq = artist.point_seq
    ts = point_seq.ts
    values = point_seq.values

    ax.plot(
        ts,
        values,
        marker=artist.marker,
        color=artist.color,
        label=artist.label,
    )

    for i in range(2):
        array_idx = 0 - i
        point = (ts[array_idx], values[array_idx])
        ax.scatter(*point, color=artist.color)
        ax.annotate(
            f"{values[array_idx]:.0f}",
            point,
            textcoords="offset points",
            xytext=(0, 10),
            ha="center",
            color=artist.color,
        )


def _plot_and_format(ax: Axes, artists: list[_Artist]) -> None:
    for artist in artists:
        _plot_and_annotate(ax, artist)

    ax.set_xlabel("Years")
    ax.set_ylabel("Amount (DKK)")
    ax.legend()
    plt.tight_layout()


def plot(results: "Results") -> Figure:
    fig, ax = plt.subplots(1, figsize=(8, 6))

    artists = [
        _HomeValuesArtist(results.home_values),
        _NetFinancialValuesArtist(results.net_investment_values),
        _LoanValuesArtist(results.amortized_loan),
        _TotalValuesArtist(results.total_values),
    ]

    if results.first_shortfall_month is not None:
        # Monthly time points are in years: month m is at m / 12.
        ax.axvline(
            results.first_shortfall_month / 12,
            color="grey",
            linestyle="--",
            label="First shortfall",
        )

    _plot_and_format(ax, artists)

    return fig


@dataclass
class Results:
    home_values: _HomeValues
    realkredit_loan: _RealkreditLoan
    amortized_loan: AmortizedLoan
    monthly_funds: _MonthlyFunds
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
    realkredit_loan = _RealkreditLoan(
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

    home_values = _HomeValues(
        cfg.n_years, cfg.home_price, cfg.home_appreciation_rate
    )
    home_taxes = _HomeTaxes(
        cfg.n_years, home_values, cfg.national_home_price_growth_rate
    )

    net_income = _IndexedMonthlyAmounts(
        cfg.n_years, cfg.init_net_monthly_income, cfg.wage_growth_rate
    )
    living_expenses = _IndexedMonthlyAmounts(
        cfg.n_years, cfg.init_monthly_living_expenses, cfg.inflation_rate
    )
    monthly_funds = _MonthlyFunds(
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
