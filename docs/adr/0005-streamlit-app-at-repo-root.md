# 0005: Put the Streamlit app at the repo root, with an optional extra

- Status: Accepted
- Date: 2026-11-23

## Context
The showcase needs a web app. Options for its place: a script at the
repo root, `streamlit_app.py`, which is the default file name of
Streamlit Community Cloud; or a module in the package with a
`homefin-app` entry point. Library and CLI users should not have to
install a web framework.

## Decision
The app is the script `streamlit_app.py` at the repo root. Streamlit and
Plotly, which the app uses for its interactive charts, are in the
optional `app` extra; the library keeps matplotlib for `plot`.

## Consequences
`uv sync` and the CLI stay without Streamlit; CI and app development use
`uv sync --extra app`. The app uses absolute imports and is not part of
the installed package. mypy checks it through the `files` list in
`pyproject.toml`.
