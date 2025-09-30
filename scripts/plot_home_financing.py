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

    parser.add_argument('--v',
                        dest='verbose',
                        action='store_true',
                        help='Print detailed information.'
    )

    args = parser.parse_args()
    args = vars(args)
    return args


class _HomeValuesArtist:
    def __init__(self, points):
        self.label = 'Home value'
        self.color = 'blue'
        self.points = points


class _NetFinancialValuesArtist:
    def __init__(self, points):
        self.label = 'Net investment values'
        self.color = 'red'
        self.points = points


class _TotalValuesArtist:
    def __init__(self, points):
        self.label = 'Total values'
        self.color = 'k'
        self.points = points


class _LoanPaymentsArtist:
    def __init__(self, points):
        self.label = 'Loan payments'
        self.color = 'orange'
        self.points = points


class _RentefradragArtist:
    def __init__(self, points):
        self.label = 'Rentefradrag'
        self.color = 'brown'
        self.points = points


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
    payment_schedule = output['amortized_loan'].get_payment_schedule()
    monthly_payment = (
        payment_schedule['principal_values'][0] +
        payment_schedule['interest_values'][0]
    )
    print(
        f'- Each month, pay back {monthly_payment:.2f} DKK, '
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


def _plot(output):
    fig, ax = plt.subplots(1, figsize=(8, 6))

    artists = [_HomeValuesArtist(output['home_values']),
               _NetFinancialValuesArtist(output['net_investment_returns']),
               _LoanPaymentsArtist(output['amortized_loan']),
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
