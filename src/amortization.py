from functools import cached_property


class _Loan:
    def __init__(self, amount, n_years, interest_rate):
        self.amount = amount
        self._n_years = n_years
        self._interest_rate = interest_rate
        self._months_per_year = 12

    @cached_property
    def monthly_rate(self):
        return self._interest_rate / self._months_per_year

    @cached_property
    def total_months(self):
        return self._n_years * self._months_per_year

    @cached_property
    def monthly_payment(self):
        monthly_payment = self.amount * (
            (self.monthly_rate * (1 + self.monthly_rate)**self.total_months)
            / ((1 + self.monthly_rate)**self.total_months - 1)
        )

        return monthly_payment


def _calc_and_print_amortization(loan):
    monthly_payment = loan.monthly_payment
    print(f'Monthly payment: {monthly_payment:.2f}')

    remaining_amount = loan.amount
    for month in range(1, loan.total_months + 1):
        interest = remaining_amount * loan.monthly_rate
        principal = monthly_payment - interest

        remaining_amount -= monthly_payment
        remaining_amount += interest

        print(
            f'{month}: {principal:.2f} (principal) + {interest:.2f} (interest) '
            f'= {monthly_payment:.2f} (total)'
        )


def _main():
    loan = _Loan(amount=220000, n_years=15, interest_rate=0.04)

    _calc_and_print_amortization(loan)


if __name__ == '__main__':
    _main()
