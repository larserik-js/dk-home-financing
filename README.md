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

The web app needs Streamlit, an optional extra; include it with:
```sh
uv sync --extra app
```

To use `homefin` from any folder without `uv run`, install it as a tool
instead:
```sh
uv tool install .
```

## Quickstart
`homefin` models the financing of a Danish home purchase, prints a summary
and saves a plot, `home_financing.pdf`, in the current folder (or the
folder given with `-o`/`--output`). Every parameter has a default; list
them with `--help`. The most used ones have one-letter flags: `-p` (home
price), `-l` (loan amount) and `-a` (home appreciation rate). Rates are given
in percent, e.g. `-a 5` for 5% a year.
```sh
uv run homefin --help
```

Example: a 6M DKK home with a 4.8M DKK loan and 1.5M DKK in cash:
```console
$ uv run homefin -p 6000000 -l 4800000 --cash 1500000 -o plots
- Initial cash = 1500000.00 DKK.
- Home price = 6000000.00 DKK.
- Take a loan of 4908000.00 DKK, corresponding to 80% of the price, kurstab and kursskæring included.
- Pay 63656.25 DKK in loan fees.
- Buy the home with the borrowed money, and 1200000.00 DKK as down payment.
- Invest 236343.75 DKK (available cash after loan plus residual income).
- Each month, pay 25204.60 DKK in loan payments (increases after interest-only period)!
- Each month, invest the residual household income.
- Final net worth after 30 years: 60298168.67 DKK.
Saved plot to plots/home_financing.pdf.
```

Invalid values are reported per option, with exit code 2:
```console
$ uv run homefin -p 0
usage: homefin [-h] [-o DIR] [-p PRICE] [-a APPRECIATION] [--cash CASH]
...
homefin: error: argument -p/--price: Input should be greater than 0
```

## Web app
A Streamlit app shows the scenario in the browser, with the inputs in a
sidebar. A second tab shows a heatmap of the final net worth over home
prices and appreciation rates, with the other inputs from the sidebar.
With the `app` extra installed (see Setup), start it from the project root
folder; it opens at http://localhost:8501:
```sh
uv run streamlit run streamlit_app.py
```

## Research scripts
Run these from the project root folder, since they write their results
to `outputs/`:

| Script | Description |
|---|---|
| `final_portfolio_vals.py` | Compares final portfolio values of home financing scenarios across loan amounts and home prices. |
| `monthly_payments.py` | Monthly loan payments for a range of loan amounts and interest rates. |
| `real_estate_returns.py` | Historical price development of Danish real estate by area (from Boliga). |

## Meta
Lars Erik J. Skjegstad - lars_erik_skjegstad@hotmail.com

This repository exists for demonstration purposes only, and thus does not come with a license.
