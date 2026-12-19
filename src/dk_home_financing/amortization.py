"""The loan's monthly payments and remaining debt: an annuity loan.

The loan rate is nominal, compounded monthly (ADR 0001). During an
interest-only period only interest is paid; afterwards a fixed monthly
payment repays the principal over the remaining months.

Each payment is made at the end of its month, and its interest is the
monthly rate on the debt at the start of that month. Amounts are not
rounded.
"""

import math
from functools import cached_property
from typing import TypedDict

import numpy as np

from .sequences import MonthlySequence
from .typing_aliases import FloatArray


class PaymentSchedule(TypedDict):
    """Monthly principal, interest and total payments, 0 at index 0."""

    principal_values: FloatArray
    interest_values: FloatArray
    total_values: FloatArray


def annuity_payment[T: (float, FloatArray)](
    principal: T, monthly_rate: float, n_months: int
) -> T:
    """Fixed monthly payment that repays principal over n_months."""
    # At a 0 % rate the annuity formula is 0/0; its limit is an even split.
    if math.isclose(monthly_rate, 0.0, abs_tol=1e-12):
        return principal / n_months
    growth = (1 + monthly_rate) ** n_months
    return principal * (monthly_rate * growth / (growth - 1))


class AmortizedLoan(MonthlySequence):
    """An annuity loan's remaining debt, month by month.

    The values are negative (debt) and start at `-init_principal`;
    `loan_duration` and `n_interest_only_years` are in years. Raises
    ValueError unless `loan_duration >= 1` and
    `0 <= n_interest_only_years < loan_duration`.
    """

    def __init__(
        self,
        init_principal: float,
        nominal_interest_rate: float,
        loan_duration: int,
        n_interest_only_years: int = 0,
    ) -> None:
        if loan_duration < 1:
            raise ValueError("loan_duration must be at least 1")
        if n_interest_only_years < 0:
            raise ValueError("n_interest_only_years must not be negative")
        super().__init__(loan_duration)
        if n_interest_only_years >= loan_duration:
            raise ValueError(
                "n_interest_only_years must be less than loan_duration"
            )
        self._init_principal = init_principal
        self._nominal_interest_rate = nominal_interest_rate
        self._loan_duration = loan_duration
        self._n_interest_only_years = n_interest_only_years
        self._n_interest_only_months = n_interest_only_years * 12
        self._total_months = loan_duration * 12
        self._values = self._calc_values()

    @cached_property
    def monthly_interest_rate(self) -> float:
        """The nominal annual rate divided by 12."""
        monthly_interest_rate = self._nominal_interest_rate / 12
        return monthly_interest_rate

    @cached_property
    def monthly_payment_after_interest_only_period(self) -> float:
        """The fixed payment once principal is being repaid."""
        n_months_after_io_period = (
            self._total_months - self._n_interest_only_months
        )
        return annuity_payment(
            self._init_principal,
            self.monthly_interest_rate,
            n_months_after_io_period,
        )

    @cached_property
    def payment_schedule(self) -> PaymentSchedule:
        """The payments; index m + 1 holds the payment in month m."""
        principal_values = np.zeros_like(self._ts)
        interest_values = np.zeros_like(self._ts)

        remaining_principal = self._init_principal

        for month in range(self._total_months):
            interest = remaining_principal * self.monthly_interest_rate

            if month < self._n_interest_only_months:
                principal = 0.0
            else:
                principal = (
                    self.monthly_payment_after_interest_only_period - interest
                )

            principal_values[month + 1] = principal
            interest_values[month + 1] = interest

            remaining_principal -= principal

        total_values = principal_values + interest_values
        payment_schedule: PaymentSchedule = {
            "principal_values": principal_values,
            "interest_values": interest_values,
            "total_values": total_values,
        }

        return payment_schedule

    def _calc_values(self) -> FloatArray:
        principal_vals = self.payment_schedule["principal_values"]
        remaining_debt_vals = principal_vals.cumsum() - principal_vals.sum()
        return remaining_debt_vals
