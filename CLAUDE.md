# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

Dependencies are managed with `uv` (Python 3.12).

- Install: `uv sync` (also installs the `dev` group: pytest, ruff, mypy)
- Tests: `uv run pytest`
- Single test: `uv run pytest tests/test_tax.py::test_name`
- Lint: `uv run ruff check .`
- Format: `uv run ruff format .` (line length 79, double quotes)
- Type check: `uv run mypy` (checks `src`, `scripts` and `tests`)
- Run a tool: `uv run python scripts/plot_home_financing.py` — run from the
  repo root (scripts write to `outputs/` with relative paths).

## Architecture

- `src/dk_home_financing/` is the library; `scripts/` holds the entry-point
  scripts. Generated files go to `outputs/` (gitignored) via
  `output.OutputManager`.
- **Time series** (`sequences.py`): `MonthlySequence` / `YearlySequence` /
  `TotalValues` subclass `PointSequence` and implement `_calc_values`;
  `amortization.AmortizedLoan` and the `home_financing` classes build on them.
- `home_financing` models Danish realkredit loans and taxes (Danish terms in
  names are intentional); `tax` holds the bracket tax functions and rates.
- `scripts/real_estate_returns.py` is a self-contained Boliga scraper with a
  parquet cache in the user cache dir.

## Working preferences

- Write one test module at a time, then stop for review.
- Bug fixes: first commit a test that shows the bug, marked
  `@pytest.mark.xfail(strict=True)`; then commit the fix, which removes
  the marker.
- New code: commit it together with its tests.
- Refactors: keep them separate from fixes; test changes they require go
  in the same commit.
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
