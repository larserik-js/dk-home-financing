import matplotlib.pyplot as plt
import numpy as np


_YEARS = 30


def _calc_monthly_rate(interest_rate):
    return interest_rate / 12


def _calc_total_months():
    return _YEARS * 12


def _calc_monthly_payment(loan_amount, monthly_rate, total_months):
    monthly_payment = loan_amount * (
        (monthly_rate * (1 + monthly_rate)**total_months)
        / ((1 + monthly_rate)**total_months - 1)
    )
    return monthly_payment


def main():
    interest_rates = np.linspace(0.02, 0.06, 5, endpoint=True)
    
    total_months = _calc_total_months()
    loan_amounts = np.linspace(1000000, 5000000, 100, endpoint=True)
    for interest_rate in interest_rates:
        monthly_rate = _calc_monthly_rate(interest_rate)
        monthly_payment = _calc_monthly_payment(
            loan_amounts, monthly_rate, total_months
        )
        
        plt.plot(loan_amounts, monthly_payment, label=f'{interest_rate:.2f}')

    plt.xlabel('Loan amount (DKK)')
    plt.ylabel('Monthly payment (DKK)')
    plt.legend(title='Interest rate:', loc='best')
    plt.show()


if __name__ == '__main__':
    main()
