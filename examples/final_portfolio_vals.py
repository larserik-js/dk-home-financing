import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import numpy as np

from personal_economy import home_financing, io_utils


def _get_final_vals_by_lr(loan_amounts, loan_interest_rates, cfg, cache_path):
    if cache_path.exists():
        final_vals_by_lr = io_utils.load_pkl(cache_path)
    else:
        final_vals_by_lr = {}
        for lr in loan_interest_rates:
            final_values = []

            for loan_amount in loan_amounts:
                cfg.loan_interest_rate = lr
                cfg.loan_amount = loan_amount

                results = home_financing.calc_results(cfg)

                final_value = results.total_values.values[-1]

                final_values.append(final_value)
            final_vals_by_lr[lr] = final_values
        io_utils.save_pkl(cache_path, final_vals_by_lr)
    
    return final_vals_by_lr


def _main():
    output = io_utils.OutputManager(
        home_financing.OUTPUT_TYPE_DIR, base_dir='outputs'
    )

    home_appreciation_rate = 0.03
    home_price = 5.0e6
    init_cash = 6.7e6

    init_cfg = home_financing.HomeFinancingConfig(
        home_appreciation_rate=home_appreciation_rate,
        home_price=home_price,
        init_net_monthly_income=55_000,
        init_monthly_disposable_income=25_000,
        init_cash=init_cash
    )

    loan_amounts = np.arange(1.5e6, 5.0e6, 5e4, dtype=float)
    loan_interest_rates = np.arange(0.02, 0.07, 0.01, dtype=float)

    cache_path = output.cache_path('final_vals_by_lr')
    final_vals_by_lr = _get_final_vals_by_lr(
        loan_amounts, loan_interest_rates, init_cfg, cache_path
    )

    fig, ax = plt.subplots(figsize=(6,4))

    for lr in loan_interest_rates:
        final_vals = final_vals_by_lr[lr]

        ax.plot(
            loan_amounts, final_vals, label=f'{lr:.3f}'
        )
    
    ax.yaxis.set_major_formatter(
        ticker.FuncFormatter(lambda v, _: f'{v/1e6:.0f}')
    )
    ax.set_ylabel('Value after loan period (millions)')
    ax.set_xlabel('Loan amount')
    ax.legend(title='Loan interest rate', fontsize=8, loc='best')
    fig.tight_layout()

    output_path = output.file_path('final_portfolio_vals.pdf')
    fig.savefig(output_path)
    

if __name__ == '__main__':
    _main()
