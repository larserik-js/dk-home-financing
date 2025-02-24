_LOAN_AMOUNT = 220000
_YEARS = 15
_INTEREST = 0.04


class Loan:
    def __init__(self):
        self._months_per_year = 12
        self._monthly_rate = self._calc_monthly_rate()
        self._total_months = self._calc_total_months()
        self._monthly_payment = self._calc_monthly_payment()

    def _calc_monthly_rate(self):
        return _INTEREST / self._months_per_year

    def _calc_total_months(self):
        return _YEARS * self._months_per_year

    def _calc_monthly_payment(self):
        monthly_payment = _LOAN_AMOUNT * (
            (self._monthly_rate * (1 + self._monthly_rate)**self._total_months)
            / ((1 + self._monthly_rate)**self._total_months - 1)
        )

        return monthly_payment
    
    def get_monthly_rate(self):
        return self._monthly_rate
    
    def get_total_months(self):
        return self._total_months

    def get_monthly_payment(self):
        return self._monthly_payment


def _calc_and_print_amortization(loan):
    monthly_payment = loan.get_monthly_payment()
    print(f'Monthly payment: {monthly_payment:.2f}')

    remaining_amount = _LOAN_AMOUNT
    monthly_rate = loan.get_monthly_rate()
    for month in range(1, loan.get_total_months() + 1):
        interest = remaining_amount * monthly_rate
        principal = monthly_payment - interest

        remaining_amount -= monthly_payment
        remaining_amount += interest

        print(
            f'{month}: {principal:.2f} (principal) + {interest:.2f} (interest) '
            f'= {monthly_payment:.2f} (total)'
        )


def main():
    loan = Loan()
    _calc_and_print_amortization(loan)


if __name__ == '__main__':
    main()
