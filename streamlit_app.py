"""Web app for one home financing scenario.

Run from the repo root: `uv run streamlit run streamlit_app.py`.
Streamlit reruns this script from the top on every user interaction, so
the widget values below are always the current inputs.
"""

import math
from typing import cast

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from pydantic import ValidationError

from dk_home_financing import Config, calc_results, plot
from dk_home_financing.sweep import (
    Status,
    best_ratio_grid,
    loan_to_value_curve,
    price_appreciation_grid,
)
from dk_home_financing.fields import (
    FIELD_GROUPS,
    error_message,
    field_choices,
    field_type,
    is_fraction,
)

# Short widget labels; the field descriptions become the help tooltips.
_LABELS = {
    "home_price": "Home price (DKK)",
    "home_appreciation_rate": "Home appreciation (%/year)",
    "init_cash": "Initial cash (DKK)",
    "init_net_monthly_income": "Net monthly income (DKK)",
    "init_monthly_living_expenses": "Monthly living expenses (DKK)",
    "n_adults": "Adults",
    "loan_amount": "Loan amount (DKK)",
    "loan_interest_rate": "Loan interest rate (%/year)",
    "interest_only_years": "Interest-only years",
    "n_years": "Years",
    "financial_return_rate": "Investment return (%/year)",
    "wage_growth_rate": "Wage growth (%/year)",
    "inflation_rate": "Inflation (%/year)",
    "national_home_price_growth_rate": "National home price growth (%/year)",
    "equity_tax_cutoff_growth_rate": "Equity tax cutoff growth (%/year)",
}


def _field_input(name: str) -> object:
    """Show the field's sidebar widget and return its value for Config."""
    field = Config.model_fields[name]
    label = _LABELS[name]
    # The key names the widget, so tests can find it by field name.
    key, help_text = name, field.description
    choices = field_choices(name)
    if choices is not None:
        return st.sidebar.radio(
            label,
            choices,
            index=choices.index(field.default),
            horizontal=True,
            key=key,
            help=help_text,
        )
    if is_fraction(name):
        percent = st.sidebar.number_input(
            label,
            value=float(field.default) * 100,
            step=0.5,
            key=key,
            help=help_text,
        )
        return percent / 100
    if field_type(name) is int:
        return st.sidebar.number_input(
            label, value=int(field.default), step=1, key=key, help=help_text
        )
    return st.sidebar.number_input(
        label,
        value=float(field.default),
        step=1000.0,
        format="%.0f",
        key=key,
        help=help_text,
    )


def _dkk(amount: float) -> str:
    return f"{amount:,.0f} DKK"


st.title("Danish home financing")

values = {}
for group, names in FIELD_GROUPS.items():
    st.sidebar.subheader(group)
    for name in names:
        values[name] = _field_input(name)

try:
    cfg = Config.model_validate(values)
except ValidationError as e:
    for error in e.errors(include_url=False):
        loc = error["loc"]
        # A model validator has no location; its message names the fields.
        prefix = f"{_LABELS[str(loc[0])]}: " if loc else ""
        st.error(prefix + error_message(error))
    st.stop()


def _show_scenario(cfg: Config) -> None:
    """The scenario tab: key figures and values over time."""
    results = calc_results(cfg)
    if results is None:
        st.error(
            "Not affordable: the cash does not cover the down payment and fees."
        )
        return

    loan = results.realkredit_loan
    # Two rows of three; st.columns stack on narrow screens.
    row1 = st.columns(3)
    row1[0].metric(
        f"Net worth after {cfg.n_years} years",
        _dkk(results.final_net_worth),
        help="Home value plus investments, minus the remaining loan",
    )
    row1[1].metric(
        "First monthly payment",
        _dkk(results.first_monthly_payment),
        help="Rises after an interest-only period",
    )
    row1[2].metric(
        "Initial investment",
        _dkk(results.init_investment),
        help="Cash left after the down payment and loan fees",
    )
    row2 = st.columns(3)
    row2[0].metric(
        "Loan principal",
        _dkk(loan.init_principal),
        help=f"{loan.loan_to_value_ratio:.0%} of the price, kurstab and"
        " kursskæring included",
    )
    row2[1].metric("Down payment", _dkk(loan.down_payment))
    row2[2].metric("Loan fees", _dkk(loan.fees))

    if results.first_shortfall_month is not None:
        month = results.first_shortfall_month
        st.warning(
            f"The monthly funds go negative from month {month} (year"
            f" {(month - 1) // 12 + 1}); later values are rough."
        )

    st.pyplot(plot(results))


# The heatmap has one cell per slider step, so its resolution follows the
# values, not a cell count.
_PRICE_STEP = 100_000.0  # DKK
_RATE_STEP = 0.005


def _steps(bounds: tuple[float, float], step: float) -> np.ndarray:
    """The multiples of `step` between the bounds, both included."""
    # Integer multiples, so that the values have no accumulated error;
    # the tolerance keeps bounds that are multiples despite float error.
    first = math.ceil(bounds[0] / step - 1e-9)
    last = math.floor(bounds[1] / step + 1e-9)
    return np.arange(first, last + 1) * step


# The heatmap tabs share their ranges: each slider has a twin in the other
# tab, and changing one copies its value to the twin.
_RANGE_TWINS = {
    "rate_range": "best_rate_range",
    "price_range": "best_price_range",
    "best_rate_range": "rate_range",
    "best_price_range": "price_range",
}
_DEFAULT_RANGES = {"rate_range": (2.0, 8.0), "price_range": (5.0, 13.0)}


def _copy_to_twin(key: str) -> None:
    st.session_state[_RANGE_TWINS[key]] = st.session_state[key]


def _range_sliders(
    rate_key: str, price_key: str
) -> tuple[tuple[float, float], tuple[float, float]]:
    """The appreciation and price range sliders, in slider units."""
    # Session state, not `value=`: the twin may have set the value.
    for key, default in _DEFAULT_RANGES.items():
        st.session_state.setdefault(key, default)
        st.session_state.setdefault(_RANGE_TWINS[key], default)
    rate_range = st.slider(
        "Appreciation rates (%/year)",
        -5.0,
        15.0,
        step=_RATE_STEP * 100,
        key=rate_key,
        on_change=_copy_to_twin,
        args=(rate_key,),
    )
    price_range = st.slider(
        "Home prices (M DKK)",
        1.0,
        30.0,
        step=_PRICE_STEP / 1e6,
        key=price_key,
        on_change=_copy_to_twin,
        args=(price_key,),
    )
    # Without `value=`, the stubs type a slider as one number; these
    # sliders hold ranges, from the session state.
    Range = tuple[float, float]
    return cast(Range, rate_range), cast(Range, price_range)


@st.cache_data(show_spinner="Calculating the grid…")
def _price_appreciation_grid(
    cfg_json: str,
    price_range: tuple[float, float],
    rate_range: tuple[float, float],
) -> pd.DataFrame:
    """The heatmap's grid, cached on the inputs (in slider units)."""
    return price_appreciation_grid(
        Config.model_validate_json(cfg_json),
        _steps((price_range[0] * 1e6, price_range[1] * 1e6), _PRICE_STEP),
        _steps((rate_range[0] / 100, rate_range[1] / 100), _RATE_STEP),
    )


def _show_price_appreciation(cfg: Config) -> None:
    """The heatmap tab: final net worth per home price and appreciation."""
    st.caption(
        "Final net worth for each home price and appreciation rate, with"
        " the other inputs, including the loan amount, from the sidebar."
        " Blank cells: the loan is above 80 % of the price, or the cash"
        " does not cover the down payment and fees."
    )
    rate_range, price_range = _range_sliders("rate_range", "price_range")
    df = _price_appreciation_grid(
        cfg.model_dump_json(), price_range, rate_range
    )

    # Rows: home prices (y); columns: appreciation rates (x).
    values = df.pivot(
        index="home_price",
        columns="home_appreciation_rate",
        values="final_net_worth",
    )
    statuses = df.pivot(
        index="home_price", columns="home_appreciation_rate", values="status"
    )
    fig = go.Figure(
        go.Heatmap(
            x=values.columns.to_numpy() * 100,
            y=values.index.to_numpy() / 1e6,
            z=values.to_numpy(),
            customdata=statuses.to_numpy(),
            colorscale="YlGnBu_r",  # dark navy: low, pale yellow: high
            colorbar={"title": "DKK"},
            hovertemplate="Home price: %{y:.2f}M DKK<br>"
            "Appreciation: %{x:.1f} %/year<br>"
            "Net worth: %{z:,.0f} DKK<br>"
            "Status: %{customdata}<extra></extra>",
        )
    )
    fig.update_layout(
        xaxis_title="Home appreciation (%/year)",
        yaxis_title="Home price (M DKK)",
    )

    if df["final_net_worth"].isna().all():
        st.warning("No combination in these ranges is possible.")
    else:
        best = df.loc[df["final_net_worth"].idxmax()]
        best_value = float(best["final_net_worth"])
        best_price = float(best["home_price"])
        best_rate = float(best["home_appreciation_rate"])
        # The best home price for each appreciation rate (column).
        possible = df.dropna(subset=["final_net_worth"])
        col_best = df.loc[
            possible.groupby("home_appreciation_rate")[
                "final_net_worth"
            ].idxmax()
        ]
        fig.add_trace(
            go.Scatter(
                x=col_best["home_appreciation_rate"] * 100,
                y=col_best["home_price"] / 1e6,
                mode="lines+markers",
                line={"color": "black", "width": 1.5},
                marker={
                    "symbol": "circle",
                    "size": 9,
                    "color": "white",
                    "line": {"color": "black", "width": 1.5},
                },
                name="Highest net worth per rate",
                hoverinfo="skip",
            )
        )
        columns = st.columns(3)
        columns[0].metric("Highest net worth", _dkk(best_value))
        columns[1].metric("At home price", _dkk(best_price))
        columns[2].metric("At appreciation", f"{best_rate:.1%}/year")

    st.plotly_chart(fig)


def _show_loan_to_value(cfg: Config) -> None:
    """The loan-to-value tab: final net worth per loan-to-value ratio."""
    st.caption(
        "Final net worth for each loan-to-value ratio, with the other"
        " inputs from the sidebar. The ratios run in steps of 1 % from 0"
        " to the sidebar loan amount (the most the household can"
        " borrow), at most 80 % of the price. Gaps: the cash does not"
        " cover the down payment and fees."
    )
    df = loan_to_value_curve(cfg)

    fig = go.Figure(
        go.Scatter(
            x=df["loan_to_value_ratio"] * 100,
            y=df["final_net_worth"],
            customdata=np.column_stack([df["loan_amount"], df["status"]]),
            mode="lines+markers",
            name="Net worth",
            hovertemplate="Loan-to-value: %{x:.1f} %<br>"
            "Loan: %{customdata[0]:,.0f} DKK<br>"
            "Net worth: %{y:,.0f} DKK<br>"
            "Status: %{customdata[1]}<extra></extra>",
        )
    )
    fig.update_layout(
        xaxis_title="Loan-to-value ratio (%)",
        yaxis_title="Net worth (DKK)",
    )

    # Shortfall values are too rough to compare, as in best_ratio_grid.
    ok = df[df["status"] == Status.OK]
    if ok.empty:
        st.warning("No loan-to-value ratio is possible without a shortfall.")
    else:
        best = ok.loc[ok["final_net_worth"].idxmax()]
        best_value = float(best["final_net_worth"])
        best_ratio = float(best["loan_to_value_ratio"])
        fig.add_trace(
            go.Scatter(
                x=[best_ratio * 100],
                y=[best_value],
                mode="markers",
                marker={"symbol": "star", "size": 14},
                name="Highest net worth",
                hoverinfo="skip",
            )
        )
        columns = st.columns(3)
        columns[0].metric("Highest net worth", _dkk(best_value))
        columns[1].metric("At loan-to-value", f"{best_ratio:.1%}")
        columns[2].metric("At loan amount", _dkk(float(best["loan_amount"])))

    st.plotly_chart(fig)


# The best-ratio grid runs a loan-to-value curve per cell, so it is
# coarser than the price heatmap (about 200 cells at the default ranges).
_BEST_PRICE_STEP = 500_000.0  # DKK
_BEST_RATE_STEP = 0.01
_BEST_RATIO_STEP = 0.05


@st.cache_data(show_spinner="Calculating the grid…")
def _best_ratio_grid(
    cfg_json: str,
    price_range: tuple[float, float],
    rate_range: tuple[float, float],
) -> pd.DataFrame:
    """The best-ratio grid, cached on the inputs (in slider units)."""
    return best_ratio_grid(
        Config.model_validate_json(cfg_json),
        _steps((price_range[0] * 1e6, price_range[1] * 1e6), _BEST_PRICE_STEP),
        _steps((rate_range[0] / 100, rate_range[1] / 100), _BEST_RATE_STEP),
        step=_BEST_RATIO_STEP,
    )


def _show_best_ratio(cfg: Config) -> None:
    """The best-ratio tab: the best loan-to-value ratio per cell."""
    st.caption(
        "The loan-to-value ratio with the highest final net worth for each"
        " home price and appreciation rate, with the other inputs from the"
        " sidebar. The ratios run in steps of 5 % up to the sidebar loan"
        " amount, at most 80 % of the price; ratios whose monthly funds go"
        " negative are skipped. The cell text is the net worth at the best"
        " ratio. The cells are 0.5M DKK and 1 %/year apart, inside the"
        " ranges shared with the price × appreciation tab. Blank cells: no"
        " ratio is possible without a shortfall."
    )
    rate_range, price_range = _range_sliders(
        "best_rate_range", "best_price_range"
    )
    # The cells are the coarse steps inside the ranges.
    if not (
        _steps(
            (rate_range[0] / 100, rate_range[1] / 100), _BEST_RATE_STEP
        ).size
        and _steps(
            (price_range[0] * 1e6, price_range[1] * 1e6), _BEST_PRICE_STEP
        ).size
    ):
        st.warning(
            "The ranges hold no grid cell: this tab uses steps of"
            f" {_BEST_PRICE_STEP / 1e6:.1f}M DKK and"
            f" {_BEST_RATE_STEP:.0%}/year."
        )
        return
    df = _best_ratio_grid(cfg.model_dump_json(), price_range, rate_range)
    if df["final_net_worth"].isna().all():
        st.warning(
            "No combination in these ranges has a ratio without a shortfall."
        )

    # Rows: home prices (y); columns: appreciation rates (x).
    def pivot(column: str) -> np.ndarray:
        return df.pivot(
            index="home_price",
            columns="home_appreciation_rate",
            values=column,
        ).to_numpy()

    ratios = pivot("best_loan_to_value_ratio")
    values = pivot("final_net_worth")
    text = np.where(
        np.isnan(values), "", np.char.mod("%.0fM", np.nan_to_num(values) / 1e6)
    )
    fig = go.Figure(
        go.Heatmap(
            x=np.unique(df["home_appreciation_rate"]) * 100,
            y=np.unique(df["home_price"]) / 1e6,
            z=ratios * 100,
            text=text,
            texttemplate="%{text}",
            customdata=np.dstack([values, pivot("status")]),
            colorscale="YlGnBu_r",
            colorbar={"title": "Best ratio (%)"},
            hovertemplate="Home price: %{y:.1f}M DKK<br>"
            "Appreciation: %{x:.0f} %/year<br>"
            "Best loan-to-value: %{z:.0f} %<br>"
            "Net worth: %{customdata[0]:,.0f} DKK<br>"
            "Status: %{customdata[1]}<extra></extra>",
        )
    )
    fig.update_layout(
        xaxis_title="Home appreciation (%/year)",
        yaxis_title="Home price (M DKK)",
    )
    st.plotly_chart(fig)


price_tab, scenario_tab, ltv_tab, best_tab = st.tabs(
    ["Price × appreciation", "Scenario", "Loan-to-value", "Best loan-to-value"]
)
with price_tab:
    _show_price_appreciation(cfg)
with scenario_tab:
    _show_scenario(cfg)
with ltv_tab:
    _show_loan_to_value(cfg)
with best_tab:
    _show_best_ratio(cfg)
