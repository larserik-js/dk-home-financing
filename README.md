# Danish Home Financing
> Models the financing of a Danish home purchase: the realkredit loan, home
> value and home taxes, and investing the money left over each month.

## Setup (macOS & Linux)
Dependencies are managed with ``uv``. Clone the repository, then install
the dependencies from the project root folder:
```sh
cd dk-home-financing
uv sync
```

## Usage
`homefin` models the financing of a Danish home purchase, prints a summary
and saves a plot, `home_financing.pdf`, in the current folder (or the
folder given with `--output`). See `--help` for the parameters:
```sh
uv run homefin --help
```

The scripts below are research tools. Run them from the project root
folder, since they write their results to `outputs/`:

| Script | Description |
|---|---|
| `final_portfolio_vals.py` | Compares final portfolio values of home financing scenarios across loan amounts and home prices. |
| `monthly_payments.py` | Monthly loan payments for a range of loan amounts and interest rates. |
| `real_estate_returns.py` | Historical price development of Danish real estate by area (from Boliga). |

## Meta
Lars Erik J. Skjegstad - lars_erik_skjegstad@hotmail.com

This repository exists for demonstration purposes only, and thus does not come with a license.
