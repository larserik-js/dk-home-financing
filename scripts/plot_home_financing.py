import argparse

import matplotlib.pyplot as plt

import home_financing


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
        default=5_100_000.00,
        help='Initial cash.'
    )

    parser.add_argument(
        '--mi',
        dest='init_net_monthly_income',
        type=float,
        default=50_000.00,
        help='Net monthly household income.'
    )

    parser.add_argument(
        '--di',
        dest='init_monthly_disposable_income',
        type=float,
        default=20_000.00,
        help='Monthly required disposable income.'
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

    parser.add_argument('--v',
                        dest='verbose',
                        action='store_true',
                        help='Print detailed information.'
    )

    args = parser.parse_args()

    if args.init_net_monthly_income < args.init_monthly_disposable_income:
        parser.error(
            'Monthly disposable income cannot be larger than '
            + 'the net monthly income!'
        )

    args = vars(args)
    return args


class _Artist:
    def __init__(self, point_seq):
        self.point_seq = point_seq
        self.marker = self._get_marker()

    def _get_marker(self):
        if isinstance(self.point_seq, home_financing._ContinuousSequence):
            marker = None
        elif isinstance(self.point_seq, home_financing._MonthlySequence):
            marker = None
        elif isinstance(self.point_seq, home_financing._YearlySequence):
            marker = 'x'
        elif isinstance(self.point_seq, home_financing._TotalValues):
            marker= None
        else:
            raise ValueError(f'point_seq of type {self.point_seq}')
        return marker


class _HomeValuesArtist(_Artist):
    def __init__(self, point_seq):
        super().__init__(point_seq)
        self.label = 'Home value'
        self.color = 'blue'


class _NetFinancialValuesArtist(_Artist):
    def __init__(self, point_seq):
        super().__init__(point_seq)
        self.label = 'Net investment value'
        self.color = 'red'


class _TotalValuesArtist(_Artist):
    def __init__(self, point_seq):
        super().__init__(point_seq)
        self.label = 'Total value'
        self.color = 'k'


class _LoanValuesArtist(_Artist):
    def __init__(self, point_seq):
        super().__init__(point_seq)
        self.label = 'Loan value'
        self.color = 'orange'


def _print_info(params, output):
    print(f'- Initial cash = {params['init_cash']:.2f} DKK.')
    print(f'- Home price = {params['home_price']:.2f} DKK.')

    init_principal = output['realkredit_loan'].init_principal
    loan_to_value_ratio_pct = (
        output['realkredit_loan'].loan_to_value_ratio * 100.0
    )
    realkredit_loan_fees = output['realkredit_loan'].fees
    print(
        f'- Take a loan of {init_principal:.2f} DKK, '
        + f'corresponding to {loan_to_value_ratio_pct:.0f}% '
        + 'of the price, kurstab and kursskæring included.'
    )
    print(f'- Pay {realkredit_loan_fees:.2f} DKK in loan fees.')
    print(
        '- Buy the home with the borrowed money, '
        + f'and {output['realkredit_loan'].down_payment:.2f} DKK '
        + 'as down payment.'
    )
    print(
        f'- Invest {output['monthly_funds'].values[0]} DKK '
        + f'(available cash after loan plus residual income).'
    )
    monthly_payment = (
        output['amortized_loan'].payment_schedule['total_values'][1]
    )
    print(
        f'- Each month, pay {monthly_payment:.2f} DKK '
        + 'in loan payments.'
    )
    print(
        f'- Each month, invest {output['yearly_investments'] / 12:.2f} DKK ' +
        '(the residual household income).'
    )
    print(f'- Final net worth after {params['loan_duration']} years: '
          + f'{output['total_values'].values[-1]:.2f} DKK.')


def _plot_and_annotate(ax, artist):
    point_seq = artist.point_seq
    ts = point_seq.ts
    values = point_seq.values

    ax.plot(
        ts, values, marker=artist.marker, color=artist.color,
        label=artist.label
    )
    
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


def _plot(output):
    fig, ax = plt.subplots(1, figsize=(8, 6))

    artists = [_HomeValuesArtist(output['home_values']),
               _NetFinancialValuesArtist(output['net_investment_returns']),
               _LoanValuesArtist(output['amortized_loan']),
               _TotalValuesArtist(output['total_values'])]

    _plot_and_format(ax, artists)
    plt.show()


def _main():
    params = _get_params()

    output = home_financing.calc_output(params)

    if params['verbose']:
        _print_info(params, output)

    _plot(output)


if __name__ == '__main__':
    _main()
