import argparse
from dataclasses import dataclass
import sys

import matplotlib.pyplot as plt
import numpy as np


def _get_params():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        '--hp',
        dest='home_price',
        type=float,
        default=1e7,
        help='The home price.'
    )

    parser.add_argument(
        '--b',
        dest='init_cash',
        type=float,
        default=5100000.00,
        help='Initial cash.'
    )

    parser.add_argument(
        '--l',
        dest='loan_amount',
        type=float,
        default=5e6,
        help='The loan amount.'
    )

    parser.add_argument(
        '--n',
        dest='loan_duration',
        type=int,
        default=30,
        help='The loan duration (in years).'
    )

    parser.add_argument(
        '--lr',
        dest='loan_interest_rate',
        type=float,
        default=0.04,
        help='The loan interest rate.'
    )

    parser.add_argument(
        '--hrr',
        dest='home_appreciation_rate',
        type=float,
        default=0.07,
        help='The home appreciation rate.'
    )

    parser.add_argument(
        '--fr',
        dest='financial_return_rate',
        type=float,
        default=0.07,
        help='The financial return rate.'
    )
    args = parser.parse_args()
    args = vars(args)
    return args


@dataclass
class _TaxRates:
    capital: float = 0.42
    stocks: float = 0.42


class _RealkreditLoanFees:
    def __init__(self, nominal_loan_amount):
        self._nominal_loan_amount = nominal_loan_amount
        self._tinglysningsafgift = self._calc_tinglysningsafgift()
        self._ekspeditionsgebyr = 9000
        self._kurtage = self._calc_kurtage()
        self._kurssikring = self._calc_kurssikring()
        self._lawyer_fees = 8000
        self._tot_fees = self._calc_tot_fees()

    def _calc_tinglysningsafgift(self):
        fixed_fee = 1825 # Year 2023
        tinglysningsafgift = fixed_fee + 0.0145 * self._nominal_loan_amount
        reduced_tinglysningsafgift = 0.25 * tinglysningsafgift
        return reduced_tinglysningsafgift
    
    def _calc_kurtage(self):
        kurtage = 0.0015 * self._nominal_loan_amount
        return kurtage
    
    def _calc_kurssikring(self):
        kurssikring = 0.005 * self._nominal_loan_amount
        return kurssikring

    def _calc_tot_fees(self):
        if not np.isclose(self._nominal_loan_amount, 0.0):
            tot_fees = (
                self._tinglysningsafgift + self._ekspeditionsgebyr +
                self._kurtage + self._kurssikring + self._lawyer_fees
            )
        else:
            tot_fees = 0.0
        return tot_fees

    def get_tot_fees(self):
        return self._tot_fees


class _RealkreditLoan:
    def __init__(self, loan_amount, home_price):
        self._nominal_loan_amount = loan_amount
        self._loan_to_value_ratio = loan_amount / home_price
        self._bidrag = self._calc_bidrag()
        self._kurstab = self._calc_kurstab()
        self._kursskaering = self._calc_kursskaering()
        self._expenses = self._calc_expenses()
        self._init_principal = self._calc_init_principal()
        self._fees = _RealkreditLoanFees(
            self._nominal_loan_amount
        ).get_tot_fees()
    
    def _calc_bidrag(self):
        if self._loan_to_value_ratio < 0.40:
            bidrag = 0.0033
        elif self._loan_to_value_ratio < 0.60:
            bidrag = 0.008
        else:
            bidrag = 0.01
        return bidrag

    def _calc_kurstab(self):
        kurstab = 0.02 * self._nominal_loan_amount
        return kurstab
    
    def _calc_kursskaering(self):
        kursskaering = 0.0025 * self._nominal_loan_amount
        return kursskaering
    
    def _calc_expenses(self):
        expenses = self._kurstab + self._kursskaering
        return expenses
    
    def _calc_init_principal(self):
        return self._nominal_loan_amount + self._expenses

    def get_loan_to_value_ratio(self):
        return self._loan_to_value_ratio

    def get_init_principal(self):
        return self._init_principal
    
    def get_fees(self):
        return self._fees
    
    def get_bidrag(self):
        return self._bidrag


class _AmortizedLoan:
    def __init__(self, realkredit_loan, loan_duration, loan_interest_rate):
        self._loan_interest_rate = loan_interest_rate
        self._init_principal = realkredit_loan.get_init_principal()
        self._bidrag = realkredit_loan.get_bidrag()
        self._tot_interest_rate = self._calc_tot_interest_rate()
        self._months_per_year = 12
        self._total_months = loan_duration * self._months_per_year
        self._monthly_payment = self._calc_monthly_payment()
        self._principal_amounts = np.empty(self._total_months)
        self._interest_amounts = np.empty(self._total_months)
        self._calc_payment_parts()
        self._yearly_payment = self._months_per_year * self._monthly_payment
        self._total_repayment = self._yearly_payment * loan_duration
    
    def _calc_tot_interest_rate(self):
        tot_interest_rate = self._loan_interest_rate + self._bidrag
        return tot_interest_rate

    def _calc_monthly_payment(self):
        monthly_rate = self._tot_interest_rate / self._months_per_year
        monthly_payment = self._init_principal * (
            (monthly_rate * (1 + monthly_rate) ** self._total_months)
            / ((1 + monthly_rate) ** self._total_months - 1)
        )
        return monthly_payment
    
    def _calc_payment_parts(self):
        monthly_rate = self._tot_interest_rate / self._months_per_year
        remaining_principal = self._init_principal

        for month in range(self._total_months):
            interest = remaining_principal * monthly_rate
            principal = self._monthly_payment - interest

            self._principal_amounts[month] = principal
            self._interest_amounts[month] = interest

            remaining_principal -= principal

    def get_interest_amounts(self):
        return self._interest_amounts

    def get_yearly_payment(self):
        return self._yearly_payment
    
    def get_total_repayment(self):
        return self._total_repayment


class _PointSequence:
    def __init__(self, n_years):
        self._ts = np.linspace(0, n_years, 1000)
        self._values = None

    def get_ts(self):
        return self._ts

    def get_values(self):
        return self._values


class _HomeValues(_PointSequence):
    def __init__(self, n_years, home_price, home_appreciation_rate):
        super().__init__(n_years)
        self._home_price = home_price
        self._home_appreciation_rate = home_appreciation_rate
        self._values = self._calc_values()

    def _calc_values(self):
        home_values = self._home_price * np.exp(
            self._home_appreciation_rate * self._ts
        )
        return home_values
    

class _HomeValuesArtist:
    def __init__(self, points):
        self.label = 'Home value'
        self.color = 'blue'
        self.points = points


class _NetFinancialValues(_PointSequence):
    def __init__(self, init_val, financial_return_rate, yearly_investments,
                 n_years):
        super().__init__(n_years)
        self._init_val = init_val
        self._financial_return_rate = financial_return_rate
        self._yearly_investments = yearly_investments
        self._gross_values = self._calc_gross_values()
        self._taxes = self._calc_taxes()
        self._values = self._calc_values()

    def _calc_gross_values(self):
        gross_returns = (
            (1 / self._financial_return_rate) * (
                (self._yearly_investments
                + self._init_val * self._financial_return_rate)
                * np.exp(self._financial_return_rate * self._ts)
                - self._yearly_investments
            )
        )
        return gross_returns
    
    def _calc_taxes(self):
        gross_returns = self._gross_values - (
            self._init_val + self._yearly_investments * self._ts
        )
        taxes = _TaxRates.stocks * gross_returns
        return taxes

    def _calc_values(self):
        net_values = self._gross_values - self._taxes
        return net_values


class _NetFinancialValuesArtist:
    def __init__(self, points):
        self.label = 'Net investment values'
        self.color = 'red'
        self.points = points


class _TotalValues(_PointSequence):
    def __init__(self, n_years, point_sequences):
        super().__init__(n_years)
        self._point_sequences = point_sequences
        self._ts = self._calc_ts()
        self._values = self._calc_values()
    
    def _calc_ts(self):
        all_ts = np.array([])
        for point_sequence in self._point_sequences:
            all_ts = np.union1d(all_ts, point_sequence._ts)
        return all_ts

    @staticmethod
    def _set_neg_idx_vals_to_zero(inds, interpolated_values):
        neg_inds = inds < 0
        interpolated_values[neg_inds] = 0
        return interpolated_values

    def _calc_interpolated_values(self, points):
        inds = np.searchsorted(
            points.get_ts(), self._ts, side='right'
        ) - 1
        interpolated_values = points.get_values()[inds]
        interpolated_values = self._set_neg_idx_vals_to_zero(
            inds, interpolated_values
        )
        return interpolated_values

    def _fill_forward(self, all_interpolated_values):
        for i, points in enumerate(self._point_sequences):
            interpolated_values = self._calc_interpolated_values(points)
            all_interpolated_values[i] = interpolated_values
        return all_interpolated_values

    def _calc_all_interpolated_values(self):
        all_interpolated_values = np.zeros(
            (len(self._point_sequences), len(self._ts))
        )
        all_interpolated_values = self._fill_forward(all_interpolated_values)
        return all_interpolated_values

    def _calc_values(self):
        all_interpolated_values = self._calc_all_interpolated_values()
        total_values = all_interpolated_values.sum(axis=0)
        return total_values

    def get_ts(self):
        return self._ts

    def get_values(self):
        return self._values


class _TotalValuesArtist:
    def __init__(self, points):
        self.label = 'Total values'
        self.color = 'k'
        self.points = points


class _LoanPayments(_PointSequence):
    def __init__(self, loan_duration, amortized_loan):
        super().__init__(loan_duration)
        self._amortized_loan = amortized_loan
        self._values = self._calc_values()

    def _calc_values(self):
        yearly_loan_payment = self._amortized_loan.get_yearly_payment()
        loan_payments = yearly_loan_payment * self._ts
        loan_payments -= loan_payments[-1]
        return loan_payments


class _LoanPaymentsArtist:
    def __init__(self, points):
        self.label = 'Loan payments'
        self.color = 'orange'
        self.points = points


class _Rentefradrag(_PointSequence):
    def __init__(self, loan_duration, amortized_loan):
        super().__init__(loan_duration)
        self._loan_duration = loan_duration
        self._amortized_loan = amortized_loan
        self._yearly = self._calc_yearly()
        self._values = self._calc_values()

    def _calc_yearly(self):
        interest_amounts = self._amortized_loan.get_interest_amounts()
        tot_rentefradrag = _TaxRates.capital * interest_amounts.sum()
        yearly_rentefradrag = tot_rentefradrag / self._loan_duration
        return yearly_rentefradrag

    def _calc_values(self):
        rentefradrag_values = self._yearly * self._ts
        return rentefradrag_values

    def get_yearly(self):
        return self._yearly


class _RentefradragArtist:
    def __init__(self, points):
        self.label = 'Rentefradrag'
        self.color = 'brown'
        self.points = points


def _calc_cash_after_loan(init_cash, down_payment, realkredit_loan):
    cash_after_loan = (
        init_cash - down_payment - realkredit_loan.get_fees()
    )
    if cash_after_loan < 0.0:
        print(f'Init cash insufficient ({cash_after_loan} DKK)')
        sys.exit()
    return cash_after_loan


def _calc_output(params):
    home_values = _HomeValues(
        params['loan_duration'], params['home_price'],
        params['home_appreciation_rate']
    )
    realkredit_loan = _RealkreditLoan(
        params['loan_amount'], params['home_price']
    )
    amortized_loan = _AmortizedLoan(
        realkredit_loan, params['loan_duration'], params['loan_interest_rate']
    )
    loan_payments = _LoanPayments(params['loan_duration'], amortized_loan)
    rentefradrag = _Rentefradrag(params['loan_duration'], amortized_loan)

    down_payment = params['home_price'] - params['loan_amount']
    cash_after_loan = _calc_cash_after_loan(
        params['init_cash'], down_payment, realkredit_loan
    )

    net_investment_returns = _NetFinancialValues(
        init_val=cash_after_loan,
        financial_return_rate=params['financial_return_rate'],
        yearly_investments=rentefradrag.get_yearly(),
        n_years=params['loan_duration']
    )

    output = {
        'home_values': home_values,
        'realkredit_loan': realkredit_loan,
        'amortized_loan': amortized_loan,
        'loan_payments': loan_payments,
        'rentefradrag': rentefradrag,
        'down_payment': down_payment,
        'cash_after_loan': cash_after_loan,
        'net_investment_returns': net_investment_returns
    }

    return output


def _print_info(params, output):
    print(f'- Initial cash = {params['init_cash']:.2f} DKK.')
    print(f'- Home price = {params['home_price']:.2f} DKK.')

    init_principal = output['realkredit_loan'].get_init_principal()
    loan_to_value_ratio_pct = (
        output['realkredit_loan'].get_loan_to_value_ratio() * 100.0
    )
    realkredit_loan_fees = output['realkredit_loan'].get_fees()
    print(
        f'- Take a loan of {init_principal:.2f} DKK, '
        + f'corresponding to {loan_to_value_ratio_pct:.0f}% '
        + 'of the price, kurstab and kursskæring included.'
    )
    print(f'- Pay {realkredit_loan_fees:.2f} DKK in loan fees.')
    print(
        '- Buy the home with the borrowed money, '
        + f'and {output['down_payment']:.2f} DKK as down payment.'
    )
    print(f'- Invest the remaining {output['cash_after_loan']:.2f} DKK.')
    print(
        '- Each year, pay back '
        + f'{output['amortized_loan'].get_yearly_payment():.2f} DKK, '
        + f'of which {output['rentefradrag'].get_yearly():.2f} DKK is '
        + 'tax deductible.'
    )
    print(
        f'- Each year, invest the money deducted from the loan payment '
        f'({output['rentefradrag'].get_yearly():.2f} DKK).'
    )


def _plot_and_annotate(ax, artist):
    points = artist.points
    ts = points.get_ts()
    values = points.get_values()

    ax.plot(ts, values, color=artist.color, label=artist.label)
    
    for i in range(2):
        array_idx = 0 - i
        point = (ts[array_idx], values[array_idx])
        ax.scatter(*point, color=artist.color)
        ax.annotate(f'{values[array_idx]:.0f}', 
                    point, 
                    textcoords="offset points", 
                    xytext=(0, 10), 
                    ha='center', 
                    color=artist.color)


def _plot_and_format(ax, artists):
    for artist in artists:
        _plot_and_annotate(ax, artist)

    ax.set_xlabel('Years')
    ax.set_ylabel('Amount (DKK)')
    ax.legend()
    plt.tight_layout()


def _plot(params, output):
    fig, ax = plt.subplots(1, figsize=(8, 6))
    point_sequences = [output['home_values'],
                       output['net_investment_returns'],
                       output['loan_payments']]
    total_values = _TotalValues(params['loan_duration'], point_sequences)

    artists = [_HomeValuesArtist(output['home_values']),
               _NetFinancialValuesArtist(output['net_investment_returns']),
               _LoanPaymentsArtist(output['loan_payments']),
               _TotalValuesArtist(total_values)]

    _plot_and_format(ax, artists)
    plt.show()


def _main():
    params = _get_params()

    output = _calc_output(params)

    _print_info(params, output)

    _plot(params, output)


if __name__ == '__main__':
    _main()
