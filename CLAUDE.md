# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

Dependencies are managed with `uv` (Python 3.12).

- Install: `uv sync` (also installs the `dev` group: pytest, ruff)
- Tests: `uv run pytest`
- Single test: `uv run pytest tests/test_assets.py::test_name`
- Lint: `uv run ruff check .`
- Format: `uv run ruff format .` (line length 79, double quotes)
- Run a tool: `uv run python scripts/rebalancing.py` — run from the repo
  root (scripts open `inputs/...` and `outputs/` with relative paths).

`scripts/rebalancing.py` and `scripts/bond_returns.py` need `API_KEY`
(ExchangeRate-API) in `.env` or the environment.

## Architecture

- `src/personal_economy/` is the library; `scripts/` holds the entry-point
  scripts (rebalancing, dividend dates, bonds, futures, home financing,
  leverage, returns). Inputs live in `inputs/` (`assets.xlsx`, YAML configs,
  `company_urls.txt`) and are read with the loaders in `io_utils`;
  generated files go to `outputs/` (gitignored) via `output.OutputManager`.
- **Rebalancing flow** (`diversification.calc_results`): validates the
  weights from `diversification_weights.yaml` (groups `assets` and `etfs`),
  builds `assets.AllAssets` (keyed by the `Category` column) and
  `assets.ETFAssets` (ETF rows, keyed by name), then
  `investments.get_investments` solves with scipy for how to split the new
  money. The ETF share of that result is split again across ETFs.
  `diversification.display` prints tables and plots.
- **Currencies**: in `assets.xlsx`, `Amount` is in that row's `Currency`.
  `Assets._values` converts each row to the portfolio currency via
  `exchange_rates.ExchangeRates.get_ex_rate(base, quote)`, which fetches
  rates once (base DKK) from ExchangeRate-API with `requests.get`.
- Errors meant for the user are `exchange_rates.ExchangeRateError` and
  `assets.MissingWeightsError`; the scripts turn them into `sys.exit`.
- **Time series** (`sequences.py`): `MonthlySequence` / `YearlySequence` /
  `TotalValues` subclass `_PointSequence` and implement `_calc_values`;
  `amortization.AmortizedLoan` and the `home_financing` classes build on them.
  `home_financing` models Danish realkredit loans and taxes (Danish terms in
  names are intentional).
- **Return math** (`returns.py`): investment growth under realized vs.
  notional (lager) taxation, used by `scripts/returns.py`.
- `dividends` scrapes dividendmax.com through `scraper.Scraper`, one thread
  per company (see Open issues).

## Testing

- Prefer real collaborators and fake only the external boundary
  (`requests.get`). `tests/conftest.py` provides `fake_get` and an
  `ex_rates` fixture (a real `ExchangeRates` backed by fixed rates from
  `tests/fakes.py`); `FakeResponse` stands in for `requests.Response`.
- Some tests exist mainly to exercise dependencies: `tests/test_scraper.py`
  runs real `pd.read_html` (lxml), and
  `tests/test_display.py::test_plot_can_be_saved_as_png` exercises Pillow.

## Working preferences

- Write one test module at a time, then stop for review.
- Commit code changes and their tests separately (code first).
- When asked to "suggest", "propose" or "show", describe the change without
  editing files.

## Dependency upgrades (Dependabot alerts)

1. Treat Dependabot's `~> X.Y.Z` as a minimum only; upgrade to the newest
   release: `uv lock --upgrade-package <pkg>`, then `uv sync`.
2. If the package is a direct dependency, raise its lower bound in
   `pyproject.toml` to the alert's minimum, then `uv lock`.
3. Check that the `uv.lock` diff touches only that package.
4. Run the full test suite; one commit per package, only if it passes.

## Open issues

- `Scraper.get_dfs_by_company` (`src/personal_economy/scraper.py`) loses
  exceptions raised in its per-company threads (parse failure, no
  "Currency" table, network error), so that company is silently missing.
  Planned fix: a failing test that shows the bug first, then the fix as a
  separate commit.

## Long-term direction

The repo is being split into focused repositories, each to become a
showcase app. The plan and a commit-level todo list live in `ROADMAP.md`,
a local file that is never committed. Order: Danish home financing first
(`home_financing`, `amortization`, `sequences`, `tax`, `output` and their
scripts), then polish rebalancing in place, then possibly dividends.
Until then, avoid adding new cross-tool dependencies between the
clusters: rebalancing, dividends, Danish home financing, and small
calculators (bonds, futures, leverage, returns).
