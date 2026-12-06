"""Plot monthly annuity payments against the loan amount.

One line per nominal loan interest rate (the ranges are set in `main`).
Writes the plot to `outputs/monthly_payments.pdf`.

Run from the repo root: `uv run python scripts/monthly_payments.py`.
"""

from functools import cached_property

import matplotlib.pyplot as plt
from matplotlib.figure import Figure
import numpy as np

from dk_home_financing.amortization import annuity_payment
from dk_home_financing.output import OutputManager
from dk_home_financing.typing_aliases import FloatArray


class _Results:
    def __init__(
        self, min_loan_amount: float, max_loan_amount: float, n_years: int
    ) -> None:
        self._min_loan_amount = min_loan_amount
        self._max_loan_amount = max_loan_amount
        self._n_years = n_years

    @cached_property
    def interest_rates(self) -> FloatArray:
        return np.linspace(0.01, 0.06, 6, endpoint=True)

    @staticmethod
    def _calc_monthly_interest_rate(interest_rate: float) -> float:
        return interest_rate / 12

    @cached_property
    def loan_amounts(self) -> FloatArray:
        loan_amounts = np.linspace(
            self._min_loan_amount, self._max_loan_amount, 100, endpoint=True
        )
        return loan_amounts

    @cached_property
    def _total_months(self) -> int:
        return self._n_years * 12

    def _calc_monthly_payment(self, monthly_rate: float) -> FloatArray:
        return annuity_payment(
            self.loan_amounts, monthly_rate, self._total_months
        )

    @cached_property
    def monthly_payments_by_interest_rate(self) -> dict[str, FloatArray]:
        monthly_payments_by_interest_rate: dict[str, FloatArray] = {}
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


def _calc_results(
    min_loan_amount: float, max_loan_amount: float, n_years: int = 30
) -> _Results:
    return _Results(min_loan_amount, max_loan_amount, n_years)


def _plot(results: _Results) -> Figure:
    fig, ax = plt.subplots()

    for interest_rate in results.interest_rates:
        monthly_payments = results.monthly_payments_by_interest_rate[
            str(interest_rate)
        ]
        ax.plot(
            results.loan_amounts,
            monthly_payments,
            label=f"{interest_rate:.2f}",
        )

    ax.set_xlabel("Loan amount (DKK)")
    ax.set_ylabel("Monthly payment (DKK)")
    ax.legend(title="Interest rate:", loc="best")

    return fig


def main() -> None:
    """Plot the payments for 1-5M DKK loans over 30 years; save it."""
    min_loan_amount = 1e6
    max_loan_amount = 5e6
    n_years = 30

    results = _calc_results(min_loan_amount, max_loan_amount, n_years)

    fig = _plot(results)

    output = OutputManager(base_dir="outputs")
    output_path = output.file_path("monthly_payments.pdf")
    fig.savefig(output_path)
    print(f"Saved plot to {output_path}.")


if __name__ == "__main__":
    main()
