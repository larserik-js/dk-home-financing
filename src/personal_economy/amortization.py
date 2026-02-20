from functools import cached_property

import numpy as np

from .utils import MonthlySequence


class AmortizedLoan(MonthlySequence):
    def __init__(self, init_principal, eff_interest_rate, loan_duration):
        super().__init__(loan_duration)
        self._init_principal = init_principal
        self._eff_interest_rate = eff_interest_rate
        self._loan_duration = loan_duration
        self._total_months = loan_duration * 12
        self._values = self._calc_values()

    @cached_property
    def monthly_interest_rate(self):
        monthly_interest_rate = self._eff_interest_rate / 12
        return monthly_interest_rate

    @cached_property
    def monthly_payment(self):
        monthly_payment = self._init_principal * (
            (
                self.monthly_interest_rate
                * (1 + self.monthly_interest_rate) ** self._total_months
            )
            / ((1 + self.monthly_interest_rate) ** self._total_months - 1)
        )
        return monthly_payment

    @cached_property
    def payment_schedule(self):
        principal_values = np.zeros_like(self._ts)
        interest_values = np.zeros_like(self._ts)

        remaining_principal = self._init_principal

        for month in range(self._total_months):
            interest = remaining_principal * self.monthly_interest_rate
            principal = self.monthly_payment - interest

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
        for month, (principal, interest) in enumerate(
            zip(
                self.payment_schedule["principal_values"],
                self.payment_schedule["interest_values"],
            )
        ):
            if month == 0:
                continue
            print(
                f"{month}: {principal:.2f} (principal) + "
                + f"{interest:.2f} (interest) "
                f"= {self.monthly_payment:.2f} (total)"
            )
