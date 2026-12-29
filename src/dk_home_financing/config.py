"""Scenario inputs, validated with Pydantic."""

import math
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic.json_schema import JsonDict


# Effective rates must stay above -100 %.
_RATE_FLOOR = -1.0

# Realkredit loans for owner-occupied homes may not exceed 80 % of the
# price; above that, buyers need a bank loan, which is not modeled.
MAX_LOAN_TO_VALUE_RATIO = 0.8

# Marks the fields that hold rates as fractions (0.03 = 3 %), so user
# interfaces can show and accept them in percent.
FRACTION: JsonDict = {"unit": "fraction"}


def exceeds_loan_limit(loan_amount: float, home_price: float) -> bool:
    """Whether the loan is above `MAX_LOAN_TO_VALUE_RATIO` of the price.

    A loan of exactly the limit is not above it, despite float error.
    """
    max_loan = MAX_LOAN_TO_VALUE_RATIO * home_price
    return loan_amount > max_loan and not math.isclose(loan_amount, max_loan)


class Config(BaseModel):
    """The inputs of one scenario, with their defaults and limits.

    Amounts are in DKK and per household (ADR 0003); rates are fractions
    (0.03 = 3 %). Growth, appreciation and return rates must be above
    -100 %; the loan rate must be at least 0. Each field's description
    states its meaning and its assumptions. Unknown fields and values out
    of range raise `pydantic.ValidationError`, as do an interest-only
    period that is not shorter than the years simulated and a loan above
    80 % of the home price, the realkredit limit.
    """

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
    loan_amount: float = Field(
        5e6,
        ge=0,
        description="The loan amount (at most 80 % of the home price)",
    )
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

    @model_validator(mode="after")
    def _check_loan_limit(self) -> Self:
        if exceeds_loan_limit(self.loan_amount, self.home_price):
            max_loan = MAX_LOAN_TO_VALUE_RATIO * self.home_price
            raise ValueError(
                f"the loan must be at most {MAX_LOAN_TO_VALUE_RATIO:.0%} of"
                f" the home price ({max_loan:,.0f} DKK)"
            )
        return self
