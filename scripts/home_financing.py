import matplotlib.pyplot as plt
import numpy as np


_LOAN_DURATION = 30
_HOME_APPRECIATION_RATE = 0.04
_INVESTMENT_INTEREST_RATE = 0.07
_LOAN_INTEREST_RATE = 0.035
_INVESTMENT_TAX_RATE = 0.42
_CAPITAL_TAX_RATE = 0.42
_HOME_PRICE = 5e6
_INIT_CASH = _HOME_PRICE
_LOAN_TO_VALUE_RATIO = 0.5


class RealkreditLoanFees:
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
        tot_fees = (
            self._tinglysningsafgift + self._ekspeditionsgebyr + self._kurtage
            + self._kurssikring + self._lawyer_fees
        )
        return tot_fees

    def get_tot_fees(self):
        return self._tot_fees


class RealkreditLoan:
    def __init__(self):
        self._nominal_loan_amount = _HOME_PRICE * _LOAN_TO_VALUE_RATIO
        self._bidrag = self._calc_bidrag()
        self._kurstab = self._calc_kurstab()
        self._kursskaering = self._calc_kursskaering()
        self._expenses = self._calc_expenses()
        self._init_principal = self._calc_init_principal()
        self._fees = RealkreditLoanFees(
            self._nominal_loan_amount
        ).get_tot_fees()
    
    def _calc_bidrag(self):
        if _LOAN_TO_VALUE_RATIO < 0.40:
            bidrag = 0.0033
        elif _LOAN_TO_VALUE_RATIO < 0.60:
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

    def get_init_principal(self):
        return self._init_principal
    
    def get_fees(self):
        return self._fees
    
    def get_bidrag(self):
        return self._bidrag


class AmortizedLoan:
    def __init__(self, realkredit_loan):
        self._init_principal = realkredit_loan.get_init_principal()
        self._bidrag = realkredit_loan.get_bidrag()
        self._tot_interest_rate = self._calc_tot_interest_rate()
        self._months_per_year = 12
        self._total_months = _LOAN_DURATION * self._months_per_year
        self._monthly_payment = self._calc_monthly_payment()
        self._principal_amounts = np.empty(self._total_months)
        self._interest_amounts = np.empty(self._total_months)
        self._calc_payment_parts()
        self._yearly_payment = self._months_per_year * self._monthly_payment
        self._total_repayment = self._yearly_payment * _LOAN_DURATION
    
    def _calc_tot_interest_rate(self):
        tot_interest_rate = _LOAN_INTEREST_RATE + self._bidrag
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


class PointSequence:
    ts = np.linspace(0, _LOAN_DURATION, 1000)

    def __init__(self):
        self._values = None

    def get_ts(self):
        return self.ts

    def get_values(self):
        return self._values


class HomeValues(PointSequence):
    def __init__(self):
        self._values = self._calc_values()

    def _calc_values(self):
        home_values = _HOME_PRICE * np.exp(_HOME_APPRECIATION_RATE * self.ts)
        return home_values
    

class HomeValuesArtist:
    def __init__(self, points):
        self.label = 'Home value'
        self.color = 'blue'
        self.points = points


class NetInvestmentValues(PointSequence):
    def __init__(self, init_val, yearly_investments):
        self._init_val = init_val
        self._yearly_investments = yearly_investments
        self._gross_values = self._calc_gross_values()
        self._taxes = self._calc_taxes()
        self._values = self._calc_values()

    def _calc_gross_values(self):
        gross_returns = (
            (1 / _INVESTMENT_INTEREST_RATE) * (
                (self._yearly_investments
                + self._init_val * _INVESTMENT_INTEREST_RATE)
                * np.exp(_INVESTMENT_INTEREST_RATE * self.ts)
                - self._yearly_investments
            )
        )
        return gross_returns
    
    def _calc_taxes(self):
        gross_returns = self._gross_values - (self._init_val + self._yearly_investments * self.ts)
        taxes = _INVESTMENT_TAX_RATE * gross_returns
        return taxes

    def _calc_values(self):
        net_values = self._gross_values - self._taxes
        return net_values


class NetInvestmentValuesArtist:
    def __init__(self, points):
        self.label = 'Net investment values'
        self.color = 'red'
        self.points = points


class TotalValues(PointSequence):
    def __init__(self, point_sequences):
        self._point_sequences = point_sequences
        self._ts = self._calc_ts()
        self._values = self._calc_values()
    
    def _calc_ts(self):
        all_ts = np.array([])
        for point_sequence in self._point_sequences:
            all_ts = np.union1d(all_ts, point_sequence.ts)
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


class TotalValuesArtist:
    def __init__(self, points):
        self.label = 'Total values'
        self.color = 'k'
        self.points = points


class LoanPayments(PointSequence):
    def __init__(self, amortized_loan):
        self._amortized_loan = amortized_loan
        self._values = self._calc_values()

    def _calc_values(self):
        yearly_loan_payment = self._amortized_loan.get_yearly_payment()
        loan_payments = yearly_loan_payment * self.ts
        loan_payments -= loan_payments[-1]
        return loan_payments


class LoanPaymentsArtist:
    def __init__(self, points):
        self.label = 'Loan payments'
        self.color = 'orange'
        self.points = points


class Rentefradrag(PointSequence):
    def __init__(self, amortized_loan):
        self._amortized_loan = amortized_loan
        self._yearly = self._calc_yearly()
        self._values = self._calc_values()

    def _calc_yearly(self):
        interest_amounts = self._amortized_loan.get_interest_amounts()
        tot_rentefradrag = _CAPITAL_TAX_RATE * interest_amounts.sum()
        yearly_rentefradrag = tot_rentefradrag / _LOAN_DURATION
        return yearly_rentefradrag

    def _calc_values(self):
        rentefradrag_values = self._yearly * self.ts
        return rentefradrag_values

    def get_yearly(self):
        return self._yearly


class RentefradragArtist:
    def __init__(self, points):
        self.label = 'Rentefradrag'
        self.color = 'brown'
        self.points = points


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


def _plot_without_loan(axs):
    home_values = HomeValues()

    realkredit_loan = RealkreditLoan()
    amortized_loan = AmortizedLoan(realkredit_loan)
    yearly_payment = amortized_loan.get_yearly_payment()
    net_investment_returns = NetInvestmentValues(
        init_val=0.0, yearly_investments=yearly_payment
    )

    point_sequences = [home_values, net_investment_returns]
    total_values = TotalValues(point_sequences)

    artists = [HomeValuesArtist(home_values),
               NetInvestmentValuesArtist(net_investment_returns),
               TotalValuesArtist(total_values)]

    _plot_and_format(axs[0], artists)

    print('Without loan:')
    print(f'- Initial cash = {_INIT_CASH:.2f} DKK.')
    print(f'- Home price = {_HOME_PRICE:.2f} DKK.')
    print('- Buy the home with all of the cash.')
    print(
        f'- Invest the remaining {_INIT_CASH - _HOME_PRICE:.2f} DKK.'
    )
    print(
        f'- Each year, invest the money corresponding to a yearly loan payment: '
        f'{yearly_payment:.2f} DKK.'
    )
    print('')


def _plot_with_loan(axs):
    home_values = HomeValues()

    realkredit_loan = RealkreditLoan()
    amortized_loan = AmortizedLoan(realkredit_loan)
    loan_payments = LoanPayments(amortized_loan)
    rentefradrag = Rentefradrag(amortized_loan)

    cash_after_loan = (
        _INIT_CASH - (1 - _LOAN_TO_VALUE_RATIO) * _HOME_PRICE
        - realkredit_loan.get_fees()
    )

    net_investment_returns = NetInvestmentValues(
        init_val=cash_after_loan, yearly_investments=rentefradrag.get_yearly()
    )
    
    point_sequences = [home_values,
                       net_investment_returns,
                       loan_payments]
    total_values = TotalValues(point_sequences)

    artists = [HomeValuesArtist(home_values),
               NetInvestmentValuesArtist(net_investment_returns),
               LoanPaymentsArtist(loan_payments),
               TotalValuesArtist(total_values)]

    _plot_and_format(axs[1], artists)

    print('With loan:')
    print(f'- Initial cash = {_INIT_CASH:.2f} DKK.')
    print(f'- Home price = {_HOME_PRICE:.2f} DKK.')
    print(
        f'- Take a loan of {realkredit_loan.get_init_principal():.2f} DKK, '
        + f'corresponding to {_LOAN_TO_VALUE_RATIO * 100:.0f}% of the price, '
        + 'kurstab and kursskæring included.'
    )
    print(f'- Pay {realkredit_loan.get_fees():.2f} DKK in loan fees.')
    print(
        '- Buy the home with the borrowed money, '
        + f'and {(1 - _LOAN_TO_VALUE_RATIO) * _HOME_PRICE:.2f} DKK '
        + 'as down payment.'
    )
    print(f'- Invest the remaining {cash_after_loan:.2f} DKK.')
    print(
        f'- Each year, pay back {amortized_loan.get_yearly_payment():.2f} DKK, '
        f'of which {rentefradrag.get_yearly():.2f} DKK is tax deductible.'
    )
    print(
        f'- Each year, invest the money deducted from the loan payment '
        f'({rentefradrag.get_yearly():.2f} DKK).'
    )


def main():
    fig, axs = plt.subplots(2, figsize=(6, 8))
    _plot_without_loan(axs)
    _plot_with_loan(axs)

    plt.tight_layout()
    plt.show()


if __name__ == '__main__':
    main()
