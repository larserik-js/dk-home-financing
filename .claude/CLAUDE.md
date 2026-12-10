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

Read `docs/architecture.md` before changing code: layers, time series,
modeling principles, and where specifications and docstrings go.

## Working preferences

- Write one test module at a time, then stop for review.
- Tests are written by the `test-engineer` subagent
  (`.claude/agents/test-engineer.md`): audit mode for existing modules,
  spec-first mode for new code.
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

This repo is being polished into a showcase app. The plan and a commit-level todo list live in `ROADMAP.md`,
a local file that is never committed.
