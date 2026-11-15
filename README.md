# Personal Economy
> Contains tools for making better investment decisions. 

Several tools are included, among others:
* _Rebalancing_, which gives the user information on the proper amounts to invest in different financial instruments, given a portfolio risk allocation.
* _Dividend dates_, which provides information on the next payout dates and amounts for given stocks.

## Setup (macOS & Linux)
Dependencies are managed with ``uv``. Clone the repository, then install
the dependencies from the project root folder:
```sh
cd personal-economy
uv sync
```

`rebalancing.py` and `bond_returns.py` fetch exchange rates from
[ExchangeRate-API](https://www.exchangerate-api.com/). Put your API key in a
`.env` file in the project root folder:
```sh
API_KEY=<your key>
```

## Usage
Run every tool from the project root folder, since the scripts read their
inputs from `inputs/` and write results to `outputs/`:
```sh
uv run python scripts/rebalancing.py
```

| Script | Description |
|---|---|
| `rebalancing.py` | Splits new money across asset categories and ETFs to approach the target weights. Reads `inputs/assets.xlsx` and `inputs/diversification_weights.yaml` (`--nc` to skip the weights file). |
| `dividend_dates.py` | Next dividend dates and amounts for the companies in `inputs/company_urls.txt`. |
| `bond_returns.py` | Returns of the bonds in `inputs/bond_cfg.yaml`. |
| `calc_futures.py` | Margin and leverage of a futures position. |
| `plot_home_financing.py` | Models the financing of a Danish home purchase. See `--help` for the parameters. |
| `final_portfolio_vals.py` | Compares final portfolio values of home financing scenarios across loan amounts and home prices. |
| `monthly_payments.py` | Monthly loan payments for a range of loan amounts and interest rates. |
| `real_estate_returns.py` | Historical price development of Danish real estate by area (from Boliga). |
| `leverage.py` | Net return rate as a function of leverage, compared with no leverage. |
| `returns.py` | Growth of an investment with yearly deposits under different Danish tax schemes. |

## Meta
Lars Erik J. Skjegstad - lars_erik_skjegstad@hotmail.com

This repository exists for demonstration purposes only, and thus does not come with a license.
