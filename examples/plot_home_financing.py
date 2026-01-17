import argparse

from personal_economy import home_financing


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


def _print_info(params, results):
    print(f'- Initial cash = {params['init_cash']:.2f} DKK.')
    print(f'- Home price = {params['home_price']:.2f} DKK.')

    init_principal = results['realkredit_loan'].init_principal
    loan_to_value_ratio_pct = (
        results['realkredit_loan'].loan_to_value_ratio * 100.0
    )
    realkredit_loan_fees = results['realkredit_loan'].fees
    print(
        f'- Take a loan of {init_principal:.2f} DKK, '
        + f'corresponding to {loan_to_value_ratio_pct:.0f}% '
        + 'of the price, kurstab and kursskæring included.'
    )
    print(f'- Pay {realkredit_loan_fees:.2f} DKK in loan fees.')
    print(
        '- Buy the home with the borrowed money, '
        + f'and {results['realkredit_loan'].down_payment:.2f} DKK '
        + 'as down payment.'
    )
    print(
        f'- Invest {results['monthly_funds'].values[0]} DKK '
        + f'(available cash after loan plus residual income).'
    )
    monthly_payment = (
        results['amortized_loan'].payment_schedule['total_values'][1]
    )
    print(
        f'- Each month, pay {monthly_payment:.2f} DKK '
        + 'in loan payments.'
    )
    print('- Each month, invest the residual household income).')
    print(f'- Final net worth after {params['loan_duration']} years: '
          + f'{results['total_values'].values[-1]:.2f} DKK.')


def _main():
    params = _get_params()
    cfg = home_financing.HomeFinancingConfig(
        home_price=params['home_price'],
        init_cash=params['init_cash'],
        init_net_monthly_income=params['init_net_monthly_income'],
        init_monthly_disposable_income=params['init_monthly_disposable_income'],
        loan_amount=params['loan_amount'],
        loan_duration=params['loan_duration'],
        loan_interest_rate=params['loan_interest_rate'],
        home_appreciation_rate=params['home_appreciation_rate'],
        financial_return_rate=params['financial_return_rate']
    )

    results = home_financing.calc_results(cfg)

    if params['verbose']:
        _print_info(params, results)

    home_financing.plot(results)


if __name__ == '__main__':
    _main()
