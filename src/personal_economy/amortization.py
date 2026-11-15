from functools import cached_property

import numpy as np

from .sequences import MonthlySequence


class AmortizedLoan(MonthlySequence):
    def __init__(
        self,
        init_principal,
        eff_interest_rate,
        loan_duration,
        n_interest_only_years=0,
    ):
        super().__init__(loan_duration)
        self._init_principal = init_principal
        self._eff_interest_rate = eff_interest_rate
        self._loan_duration = loan_duration
        self._n_interest_only_years = n_interest_only_years
        self._n_interest_only_months = n_interest_only_years * 12
        self._total_months = loan_duration * 12
        self._values = self._calc_values()

    @cached_property
    def monthly_interest_rate(self):
        monthly_interest_rate = self._eff_interest_rate / 12
        return monthly_interest_rate

    @cached_property
    def monthly_payment_after_interest_only_period(self):
        n_months_after_io_period = (
            self._total_months - self._n_interest_only_months
        )
        monthly_payment = self._init_principal * (
            (
                self.monthly_interest_rate
                * (1 + self.monthly_interest_rate) ** n_months_after_io_period
            )
            / (
                (1 + self.monthly_interest_rate) ** n_months_after_io_period
                - 1
            )
        )
        return monthly_payment

    @cached_property
    def payment_schedule(self):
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
        payment_schedule = {
            "principal_values": principal_values,
            "interest_values": interest_values,
            "total_values": total_values,
        }

        return payment_schedule

    def _calc_values(self):
        principal_vals = self.payment_schedule["principal_values"]
        remaining_debt_vals = principal_vals.cumsum() - principal_vals.sum()
        return remaining_debt_vals

    def print_schedule(self):
        for month, (principal, interest, total) in enumerate(
            zip(
                self.payment_schedule["principal_values"],
                self.payment_schedule["interest_values"],
                self.payment_schedule["total_values"],
            )
        ):
            if month == 0:
                continue
            print(
                f"{month}: {principal:.2f} (principal) + "
                + f"{interest:.2f} (interest) "
                f"= {total:.2f} (total)"
            )
