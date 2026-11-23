# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

Dependencies are managed with `uv` (Python 3.12).

- Install: `uv sync` (also installs the `dev` group: pytest, ruff, mypy)
- Install with the web app's Streamlit (optional extra `app`):
  `uv sync --extra app`
- Tests: `uv run pytest`
- Single test: `uv run pytest tests/test_tax.py::test_name`
- Lint: `uv run ruff check .`
- Format: `uv run ruff format .` (line length 79, double quotes)
- Type check: `uv run mypy` (checks `src`, `scripts`, `tests` and
  `streamlit_app.py`)
- Run the CLI: `uv run homefin --help` (`dk_home_financing.cli`).
- Run the web app: `uv run streamlit run streamlit_app.py` (needs the
  `app` extra; Streamlit reruns the script on every interaction).
- Run a script: `uv run python scripts/final_portfolio_vals.py` — run from
  the repo root (scripts write to `outputs/` with relative paths).

## Architecture

- `src/dk_home_financing/` is the library, plus the `homefin` CLI
  (`cli.py`, a `[project.scripts]` entry point); `scripts/` holds the
  research scripts. Generated files go to `outputs/` (gitignored) via
  `output.OutputManager`.
- Public API in `__init__.py`: `Config`, `calc_results`, `Results`,
  `plot`. Danish terms in names are intentional.
- **Inputs** (`config.py`): `Config` (Pydantic); rate fields carry
  `json_schema_extra=FRACTION` so UIs can show them in percent.
- **Scenario** (`scenario.py`): `calc_results` wires the parts together
  into `Results`. The parts, each a time series:
  `realkredit` (loan, bidrag, fees) + `amortization` (annuity schedule),
  `home` (values, ejendomsværdiskat and grundskyld), `cashflow` (income,
  expenses, interest deduction), `investments` (returns, equity tax).
- **Time series** (`sequences.py`): `MonthlySequence` / `YearlySequence` /
  `TotalValues` subclass `PointSequence` and implement `_calc_values`.
  `indexation` grows amounts yearly; `tax` holds rates and bracket taxes.
- **Sweeps** (`sweep.py`): UI-free grids of scenarios that vary some
  `Config` fields; one table row per scenario, with a `Status` for
  impossible purchases (NaN) and shortfalls.
- **Field metadata** (`fields.py`): UI-free display groups, percent
  fields and input types of `Config`, shared by the CLI and the app.
- **Presentation**: `plotting.plot` (matplotlib), `cli.py`, and the
  Streamlit app `streamlit_app.py` at the repo root (a script, so absolute
  imports); imports point one way: config <- parts <- scenario <-
  plotting/cli/app.
- `scripts/real_estate_returns.py` is a self-contained Boliga scraper with a
  parquet cache in the user cache dir.

## Working preferences

- Write one test module at a time, then stop for review.
- When asked to "suggest", "propose" or "show", describe the change without
  editing files.

## Dependency upgrades (Dependabot alerts)

1. Treat Dependabot's `~> X.Y.Z` as a minimum only; upgrade to the newest
   release: `uv lock --upgrade-package <pkg>`, then `uv sync`.
2. If the package is a direct dependency, raise its lower bound in
   `pyproject.toml` to the alert's minimum, then `uv lock`.
3. Check that the `uv.lock` diff touches only that package.
4. Run the full test suite; one commit per package, only if it passes.

## Long-term direction

This repo was split out of `personal-economy` and is being polished into a
showcase app. The plan and a commit-level todo list live in `ROADMAP.md`,
a local file that is never committed.
