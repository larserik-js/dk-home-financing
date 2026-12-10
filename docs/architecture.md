# Architecture

## Overview
A library, `dk_home_financing` in `src/`, models a Danish home purchase
over a number of years: a realkredit loan, the home's value and taxes, the
household's monthly cash flow, and investing what is left each month. Three
front ends use it: the `homefin` CLI, the Streamlit web app
`streamlit_app.py` at the repo root, and the research scripts in
`scripts/`.

The public API, exported from `__init__.py`, is `Config`, `calc_results`,
`Results` and `plot`. Danish terms in names are intentional.

## Layers
Imports point one way:

```
config  <-  parts  <-  scenario  <-  sweep, plotting, cli, app
```

- **Inputs** (`config.py`): `Config` (Pydantic) holds one scenario's
  inputs. Rate fields carry `json_schema_extra=FRACTION`, so user
  interfaces can show them in percent.
- **Parts**, each a time series:
  - `realkredit`: the loan (bidrag, kurstab, fees), plus `amortization`
    (the annuity payment schedule);
  - `home`: the home's values, ejendomsværdiskat and grundskyld;
  - `cashflow`: income, expenses, loan payments, home taxes and the
    interest deduction; what is left is invested;
  - `investments`: returns on the invested funds, after the equity tax.
  - Helpers: `indexation` grows amounts yearly; `tax` holds rates and
    bracket taxes.
- **Scenario** (`scenario.py`): `calc_results` wires the parts together
  into `Results`, or returns None when the cash does not cover the down
  payment and fees.
- **Sweeps** (`sweep.py`): grids of scenarios that vary some `Config`
  fields, with one table row per scenario and a `Status` for impossible
  purchases (NaN) and shortfalls. UI-free.
- **Field metadata** (`fields.py`): display groups, percent fields and
  input types of `Config`, shared by the CLI and the app. UI-free.
- **Presentation**: `plotting.plot` (matplotlib), `cli.py`, and
  `streamlit_app.py` (a script, so absolute imports).
- `scripts/real_estate_returns.py` is a self-contained Boliga scraper with
  a parquet cache in the user cache directory. Generated files go to
  `outputs/` (gitignored) via `output.OutputManager`.

## Time series
`sequences.py`: `MonthlySequence`, `YearlySequence` and `TotalValues`
subclass `PointSequence`, which holds the time points `ts` (in years) and
the `values`; each subclass computes its values in `_calc_values`.
Monthly sequences have `12 * n_years + 1` points and yearly ones
`n_years + 1`, both starting at 0. `TotalValues` sums sequences of either
resolution on the union of their time points, holding each value until
its sequence's next point.

## Modeling principles
- Amounts are nominal. Each follows one explicit index with a constant
  effective annual rate, compounded yearly in years relative to the start
  (see `indexation`). Every assumption is stated where the amount is
  defined (`Config` field description or module docstring).
- Indices: prices (`inflation_rate`), wages (`wage_growth_rate`, also for
  the personskattelov § 20 limits such as the equity tax cutoff), national
  home prices (`national_home_price_growth_rate`, for the
  ejendomsværdiskat cutoff), and none for amounts fixed by law (the
  50,000 DKK interest deduction limit, personskattelov § 11).
- Real rules (step periods, lags, rounding) are modeled only when they
  matter for the range of outcomes between best- and worst-case rates.

## Conventions

### Where specifications live
Specifications are written before the implementation, and each piece of
information lives in one place only.

| Level | Location |
|---|---|
| Product | `docs/prd/` |
| System and decisions | this file, and `docs/adr/` |
| Interface | the public API's docstrings, `Config` field descriptions, `homefin --help` |
| Module | the module docstring |
| Class | the class docstring |
| Function | the function docstring |

### Docstrings
Tests go through the public API, so the public docstrings are the
specification tests are written from.

1. A module docstring states the module's domain rules and their sources.
2. Every public module, class and function has a docstring (ruff's `D1`
   rules, not in tests).
3. A private helper has a docstring when its logic is not obvious; one
   whose name says it all has none. `__init__` is covered by the class
   docstring.
4. A private helper that needs its own tests is made public, in its module
   or another, or else documented.

### Tests
- Tests are written from the specifications above, not from the code,
  and follow the user-visible behavior they state.
- Spec coverage is the goal: every behavior a public specification states
  has at least one test.
- Branch coverage is measured (`uv run pytest --cov`, configured in
  `pyproject.toml`) to check the spec coverage. An uncovered line points
  to a missing specification or to unused code; it is not a reason to
  write a test against the code.
