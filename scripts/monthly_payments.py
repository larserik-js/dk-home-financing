from functools import cached_property

import matplotlib.pyplot as plt
import numpy as np


class _Results:
    def __init__(self, min_loan_amount, max_loan_amount, n_years):
        self._min_loan_amount = min_loan_amount
        self._max_loan_amount = max_loan_amount
        self._n_years = n_years

    @cached_property
    def interest_rates(self):
        return np.linspace(0.01, 0.06, 6, endpoint=True)

    @staticmethod
    def _calc_monthly_interest_rate(interest_rate):
        return interest_rate / 12

    @cached_property
    def loan_amounts(self):
        loan_amounts = np.linspace(
            self._min_loan_amount, self._max_loan_amount, 100, endpoint=True
        )
        return loan_amounts

    @cached_property
    def _total_months(self):
        return self._n_years * 12

    def _calc_monthly_payment(self, monthly_rate):
        monthly_payment = self.loan_amounts * (
            (monthly_rate * (1 + monthly_rate) ** self._total_months)
            / ((1 + monthly_rate) ** self._total_months - 1)
        )
        return monthly_payment

    @cached_property
    def monthly_payments_by_interest_rate(self):
        monthly_payments_by_interest_rate = dict()
        for interest_rate in self.interest_rates:
            monthly_interest_rate = self._calc_monthly_interest_rate(
                interest_rate
            )
            monthly_payments = self._calc_monthly_payment(
                monthly_interest_rate
            )

            monthly_payments_by_interest_rate[str(interest_rate)] = (
                monthly_payments
            )

        return monthly_payments_by_interest_rate


def _calc_results(min_loan_amount, max_loan_amount, n_years=30):
    return _Results(min_loan_amount, max_loan_amount, n_years)


def _plot(results):
    for interest_rate in results.interest_rates:
        monthly_payments = results.monthly_payments_by_interest_rate[
            str(interest_rate)
        ]
        plt.plot(
            results.loan_amounts,
            monthly_payments,
            label=f"{interest_rate:.2f}",
        )

    plt.xlabel("Loan amount (DKK)")
    plt.ylabel("Monthly payment (DKK)")
    plt.legend(title="Interest rate:", loc="best")
    plt.show()


def main():
    min_loan_amount = 1e6
    max_loan_amount = 5e6
    n_years = 30

    results = _calc_results(min_loan_amount, max_loan_amount, n_years)

    _plot(results)


if __name__ == "__main__":
    main()
