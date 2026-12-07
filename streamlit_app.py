"""Web app for one home financing scenario.

Run from the repo root: `uv run streamlit run streamlit_app.py`.
Streamlit reruns this script from the top on every user interaction, so
the widget values below are always the current inputs.
"""

import math
from collections.abc import Hashable
from itertools import product
from typing import Any

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from pydantic import ValidationError

from dk_home_financing import Config, Results, calc_results
from dk_home_financing.config import MAX_LOAN_TO_VALUE_RATIO
from dk_home_financing.sweep import (
    Status,
    best_ratio_grid,
    loan_to_value_curve,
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
    "init_cash": "Initial cash (DKK)",
    "init_net_monthly_income": "Net monthly income (DKK)",
    "init_monthly_living_expenses": "Monthly living expenses (DKK)",
    "n_adults": "Adults",
    "loan_amount": "Max loan amount (DKK)",
    "loan_interest_rate": "Loan interest rate (%/year)",
    "interest_only_years": "Interest-only years",
    "n_years": "Years",
    "financial_return_rate": "Investment return (%/year)",
    "wage_growth_rate": "Wage growth (%/year)",
    "inflation_rate": "Inflation (%/year)",
    "national_home_price_growth_rate": "National home price growth (%/year)",
    "equity_tax_cutoff_growth_rate": "Equity tax cutoff growth (%/year)",
}


# Help texts that differ from the field descriptions.
_HELP = {
    "loan_amount": "The most the household can borrow. It caps the loans"
    " only when the box below is ticked; the loans always stay within"
    " 80 % of the price.",
}


def _field_input(name: str) -> object:
    """Show the field's sidebar widget and return its value for Config."""
    field = Config.model_fields[name]
    label = _LABELS[name]
    # The key names the widget, so tests can find it by field name.
    key, help_text = name, _HELP.get(name, field.description)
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


st.set_page_config(layout="wide")
st.title("Danish home financing")

# The heatmap sets these per cell; Config keeps its defaults for them.
_NOT_IN_SIDEBAR = {"home_price", "home_appreciation_rate"}

values = {}
for group, names in FIELD_GROUPS.items():
    shown = [name for name in names if name not in _NOT_IN_SIDEBAR]
    if not shown:
        continue
    st.sidebar.subheader(group)
    for name in shown:
        values[name] = _field_input(name)
        if name == "loan_amount":
            cap_loan = st.sidebar.checkbox(
                "Cap the loans at the max loan amount",
                value=False,
                key="cap_loan",
                help="Unticked, every home can have a loan of up to 80 % of"
                " its price.",
            )

# In the app, loan_amount is the most the household can borrow, which may
# be above 80 % of a home's price; Config rejects that for a scenario's
# loan. The heatmap sets the price per cell, so the price here only has to
# fit the max loan.
max_loan = values["loan_amount"]
assert isinstance(max_loan, float)  # What its number input returns.
fitting_price = max(
    Config.model_fields["home_price"].default,
    max_loan / MAX_LOAN_TO_VALUE_RATIO,
)
try:
    cfg = Config.model_validate(values | {"home_price": fitting_price})
except ValidationError as e:
    for error in e.errors(include_url=False):
        loc = error["loc"]
        # A model validator has no location; its message names the fields.
        prefix = f"{_LABELS[str(loc[0])]}: " if loc else ""
        st.error(prefix + error_message(error))
    st.stop()


def _show_scenario(cfg: Config) -> None:
    """The key figures and values over time of an affordable scenario."""
    results = calc_results(cfg)
    # A cell's best ratio is always affordable, and has no shortfall.
    assert results is not None

    loan = results.realkredit_loan
    st.markdown(
        f"#### Net worth after {cfg.n_years} years:"
        f" {_dkk(results.final_net_worth)}"
    )
    # The loan first, then what is left of the cash.
    columns = st.columns(4)
    columns[0].metric(
        "Loan principal",
        _dkk(loan.init_principal),
        help=f"{loan.loan_to_value_ratio:.0%} of the price, kurstab and"
        " kursskæring included",
    )
    columns[1].metric("Down payment", _dkk(loan.down_payment))
    columns[2].metric("Loan fees", _dkk(loan.fees))
    columns[3].metric(
        "Initial investment",
        _dkk(results.init_investment),
        help="Cash left after the down payment and loan fees",
    )

    # Smaller than the net worth headline, which stays the main finding.
    st.markdown("##### Values over time")
    st.plotly_chart(_values_figure(results))


def _values_figure(results: Results) -> go.Figure:
    """A scenario's values over time; the net worth stands out."""
    # The loan is a debt (negative), so the net worth is the sum of the
    # other lines.
    series = [
        ("Home value", results.home_values, 2),
        ("Investments", results.net_investment_values, 2),
        ("Remaining loan", results.amortized_loan, 2),
        ("Net worth", results.total_values, 4),
    ]
    fig = go.Figure(
        [
            go.Scatter(
                x=values.ts,
                y=values.values,
                mode="lines",
                line={"width": width},
                name=name,
                hovertemplate="%{y:,.0f} DKK",
            )
            for name, values, width in series
        ]
    )
    # A dot on the final net worth, the headline value; on the net worth
    # trace itself, so that it takes the line's theme color.
    final = results.total_values
    sizes = np.zeros(len(final.values))
    sizes[-1] = 12
    fig.update_traces(
        selector={"name": "Net worth"},
        mode="lines+markers",
        marker={"size": sizes},
        cliponaxis=False,
    )
    fig.update_layout(
        xaxis_title="Years",
        yaxis_title="Amount (DKK)",
        hovermode="x unified",
        xaxis_hoverformat=".1f",
        legend={"orientation": "h", "y": 1.02, "yanchor": "bottom"},
    )
    return fig


# The sliders move in fine steps; the heatmap cells are the multiples of
# the grid steps inside the slider ranges. Each cell runs a loan-to-value
# curve, so the grid is coarser than the sliders (about 120 cells at the
# default ranges, about 1 s). For a finer grid, lower the grid steps, down
# to the slider steps.
_SLIDER_PRICE_STEP = 100_000.0  # DKK
_SLIDER_RATE_STEP = 0.005
_GRID_PRICE_STEP = 500_000.0  # DKK
_GRID_RATE_STEP = 0.01
_GRID_RATIO_STEP = 0.05


def _steps(bounds: tuple[float, float], step: float) -> np.ndarray:
    """The multiples of `step` between the bounds, both included."""
    # Integer multiples, so that the values have no accumulated error;
    # the tolerance keeps bounds that are multiples despite float error.
    first = math.ceil(bounds[0] / step - 1e-9)
    last = math.floor(bounds[1] / step + 1e-9)
    return np.arange(first, last + 1) * step


def _grid_prices(price_range: tuple[float, float]) -> np.ndarray:
    """The heatmap's home prices (DKK) for a slider range (M DKK)."""
    return _steps(
        (price_range[0] * 1e6, price_range[1] * 1e6), _GRID_PRICE_STEP
    )


def _grid_rates(rate_range: tuple[float, float]) -> np.ndarray:
    """The heatmap's appreciation rates for a slider range (%/year)."""
    return _steps((rate_range[0] / 100, rate_range[1] / 100), _GRID_RATE_STEP)


# Room for the finest grid over the full slider ranges (291 prices × 41
# rates) for one set of sidebar inputs; each entry is one small row.
_MAX_CACHED_CELLS = 20_000


def _cell_config(cfg: Config, price: float, rate: float) -> Config:
    """A cell's scenario, without a loan: the ratios set the loans."""
    return Config.model_validate(
        cfg.model_dump()
        | {
            "home_price": price,
            "home_appreciation_rate": rate,
            "loan_amount": 0.0,
        }
    )


def _cell_max_loan(cfg: Config, price: float, cap_loan: bool) -> float:
    """The loan that caps a cell's loan-to-value ratios.

    Uncapped, it is the realkredit limit of the price, so the sidebar's
    max loan amount plays no part.
    """
    return cfg.loan_amount if cap_loan else MAX_LOAN_TO_VALUE_RATIO * price


@st.cache_data(show_spinner=False, max_entries=_MAX_CACHED_CELLS)
def _grid_cell(cell_json: str, max_loan: float) -> dict[Hashable, Any]:
    """One heatmap cell, cached on its scenario and max loan.

    Cached per cell, not per grid: a new range then calculates only the
    cells it has not seen, and narrowing a range calculates none.
    """
    cfg = Config.model_validate_json(cell_json)
    cell = best_ratio_grid(
        cfg,
        [cfg.home_price],
        [cfg.home_appreciation_rate],
        max_loan,
        step=_GRID_RATIO_STEP,
    )
    return cell.iloc[0].to_dict()


def _price_appreciation_grid(
    cfg: Config,
    cap_loan: bool,
    price_range: tuple[float, float],
    rate_range: tuple[float, float],
) -> pd.DataFrame:
    """The heatmap's grid (ranges in slider units), from cached cells."""
    with st.spinner("Calculating the grid…"):
        rows = [
            _grid_cell(
                _cell_config(cfg, float(price), float(rate)).model_dump_json(),
                _cell_max_loan(cfg, float(price), cap_loan),
            )
            for price, rate in product(
                _grid_prices(price_range), _grid_rates(rate_range)
            )
        ]
    return pd.DataFrame(rows)


def _ratio_limit(cap_loan: bool) -> str:
    """How far the loan-to-value ratios go, for the captions."""
    if cap_loan:
        return "up to the max loan amount, at most 80 % of the price"
    return "up to 80 % of the price"


def _show_price_appreciation(cfg: Config, cap_loan: bool) -> None:
    """The heatmap: final net worth per home price and appreciation."""
    st.caption(
        "Final net worth for each home price and appreciation rate, at the"
        " loan-to-value ratio with the highest final net worth (the cell"
        " text), with the other inputs from the sidebar. The ratios run in"
        f" steps of {_GRID_RATIO_STEP:.0%} {_ratio_limit(cap_loan)}; ratios whose monthly funds go negative"
        f" are skipped. The cells are {_GRID_PRICE_STEP / 1e6:.1f}M DKK and"
        f" {_GRID_RATE_STEP:.0%}/year apart, inside the ranges. Blank"
        " cells: no ratio is possible without a shortfall."
    )
    rate_range = st.slider(
        "Appreciation rates (%/year)",
        -5.0,
        15.0,
        (2.0, 8.0),
        step=_SLIDER_RATE_STEP * 100,
        key="rate_range",
    )
    price_range = st.slider(
        "Home prices (M DKK)",
        1.0,
        30.0,
        (5.0, 13.0),
        step=_SLIDER_PRICE_STEP / 1e6,
        key="price_range",
    )
    if not (_grid_rates(rate_range).size and _grid_prices(price_range).size):
        st.warning(
            "The ranges hold no grid cell: the cells are"
            f" {_GRID_PRICE_STEP / 1e6:.1f}M DKK and"
            f" {_GRID_RATE_STEP:.0%}/year apart."
        )
        return
    df = _price_appreciation_grid(cfg, cap_loan, price_range, rate_range)

    # Rows: home prices (y); columns: appreciation rates (x).
    def pivot(column: str) -> np.ndarray:
        return df.pivot(
            index="home_price",
            columns="home_appreciation_rate",
            values=column,
        ).to_numpy()

    values = pivot("final_net_worth")
    ratios = pivot("best_loan_to_value_ratio")
    text = np.where(
        np.isnan(ratios),
        "",
        np.char.mod("%.0f%%", np.nan_to_num(ratios) * 100),
    )
    fig = go.Figure(
        go.Heatmap(
            x=np.unique(df["home_appreciation_rate"]) * 100,
            y=np.unique(df["home_price"]) / 1e6,
            z=values,
            text=text,
            texttemplate="%{text}",
            colorscale="YlGnBu_r",  # dark navy: low, pale yellow: high
            colorbar={"title": "DKK"},
            # Hover and clicks go to the cell centers below.
            hoverinfo="skip",
        )
    )
    # Heatmaps cannot be selected in Streamlit, so an invisible point at
    # each cell center takes the clicks, and the hover. With an unlimited
    # hover distance the nearest center, so the cell under the cursor,
    # is the one hovered and clicked.
    fig.add_trace(
        go.Scatter(
            x=df["home_appreciation_rate"] * 100,
            y=df["home_price"] / 1e6,
            mode="markers",
            marker={"opacity": 0},
            customdata=np.column_stack(
                [
                    df["final_net_worth"],
                    df["best_loan_to_value_ratio"] * 100,
                    df["best_loan_to_value_ratio"] * df["home_price"],
                    df["status"],
                ]
            ),
            hovertemplate="Home price: %{y:.1f}M DKK<br>"
            "Appreciation: %{x:.0f} %/year<br>"
            "Net worth: %{customdata[0]:,.0f} DKK<br>"
            "Best loan-to-value: %{customdata[1]:.0f} %<br>"
            "Loan: %{customdata[2]:,.0f} DKK<br>"
            "Status: %{customdata[3]}<extra></extra>",
            showlegend=False,
        )
    )
    fig.update_layout(
        xaxis_title="Home appreciation (%/year)",
        yaxis_title="Home price (M DKK)",
        hoverdistance=-1,
    )

    if df["final_net_worth"].isna().all():
        st.warning(
            "No combination in these ranges has a ratio without a shortfall."
        )
    else:
        best = df.loc[df["final_net_worth"].idxmax()]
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
                # Not dimmed when a cell is selected.
                unselected={"marker": {"opacity": 1}},
            )
        )
        columns = st.columns(4)
        columns[0].metric(
            "Highest net worth", _dkk(float(best["final_net_worth"]))
        )
        columns[1].metric("At home price", _dkk(float(best["home_price"])))
        columns[2].metric(
            "At appreciation",
            f"{float(best['home_appreciation_rate']):.1%}/year",
        )
        columns[3].metric(
            "At loan-to-value",
            f"{float(best['best_loan_to_value_ratio']):.0%}",
        )

    event = st.plotly_chart(
        fig, on_select="rerun", selection_mode="points", key="heatmap"
    )
    # Streamlit clears a chart's selection when its figure changes, e.g.
    # on a new input; the session state keeps the last click.
    points = event["selection"]["points"]
    if points:
        st.session_state["clicked"] = (points[0]["x"], points[0]["y"])
    _show_cell(
        cfg, cap_loan, _clicked_cell(df, st.session_state.get("clicked"))
    )


def _clicked_cell(
    df: pd.DataFrame, clicked: tuple[float, float] | None
) -> pd.Series | None:
    """The grid row of the clicked heatmap cell, if it is in the grid.

    `clicked` is the click's (rate in %/year, price in M DKK). A click from
    before the ranges changed may lie outside the grid.
    """
    if clicked is None:
        return None
    x, y = clicked
    match = df[
        np.isclose(df["home_appreciation_rate"] * 100, x)
        & np.isclose(df["home_price"] / 1e6, y)
    ]
    return None if match.empty else match.iloc[0]


def _show_cell(cfg: Config, cap_loan: bool, cell: pd.Series | None) -> None:
    """A clicked cell: its scenario at the best loan-to-value ratio, and
    its net worth per ratio."""
    if cell is None:
        st.info("Click a cell to see its scenario.")
        return
    price = float(cell["home_price"])
    rate = float(cell["home_appreciation_rate"])
    ratio = float(cell["best_loan_to_value_ratio"])
    st.subheader(f"Scenario: {_dkk(price)} at {rate:.1%}/year")
    cell_cfg = _cell_config(cfg, price, rate)
    # Each plot gets its own full-width row.
    if math.isnan(ratio):
        st.info("This cell has no loan-to-value ratio without a shortfall.")
    else:
        st.caption(
            f"At the best loan-to-value ratio, {ratio:.0%}, with the other"
            " inputs from the sidebar."
        )
        _show_scenario(
            Config.model_validate(
                cell_cfg.model_dump() | {"loan_amount": ratio * price}
            )
        )
    max_loan = _cell_max_loan(cfg, price, cap_loan)
    _show_loan_to_value(cell_cfg, max_loan, cap_loan)


# The loan-to-value curve's colors: the line and its OK points, its
# shortfall points, and the bands of impossible ratios.
_CURVE_COLOR = "#636efa"  # Plotly's first default color
_SHORTFALL_COLOR = "darkorange"
_UNAFFORDABLE_COLOR = "grey"
_ABOVE_LOAN_COLOR = "mediumpurple"


def _status_bands(
    ratios: np.ndarray, mask: np.ndarray
) -> list[tuple[float, float]]:
    """The ratio ranges of the runs of masked points.

    A run reaches halfway to its neighboring points, as the status
    between two points is unknown, and stops at the first and last ratio.
    """
    edges = np.concatenate(
        [ratios[:1], (ratios[:-1] + ratios[1:]) / 2, ratios[-1:]]
    )
    bands = []
    i = 0
    while i < len(ratios):
        if not mask[i]:
            i += 1
            continue
        j = i
        while j + 1 < len(ratios) and mask[j + 1]:
            j += 1
        bands.append((float(edges[i]), float(edges[j + 1])))
        i = j + 1
    return bands


def _show_loan_to_value(cfg: Config, max_loan: float, cap_loan: bool) -> None:
    """Final net worth per loan-to-value ratio, up to `max_loan`."""
    st.markdown("##### Net worth per loan-to-value ratio")
    above_loan = " Purple band: above the max loan amount." if cap_loan else ""
    st.caption(
        "Final net worth for each loan-to-value ratio, with the other"
        f" inputs from the sidebar. The ratios run in steps of"
        f" {_GRID_RATIO_STEP:.0%}, as in the heatmap, from 0"
        f" {_ratio_limit(cap_loan)}. Hollow orange circles: the monthly"
        " funds go negative, so the value is rough. Grey band: the cash"
        " does not cover the down payment and fees." + above_loan
    )
    df = loan_to_value_curve(cfg, max_loan, step=_GRID_RATIO_STEP)
    x = df["loan_to_value_ratio"].to_numpy() * 100
    hover = {
        "hovertemplate": "Loan-to-value: %{x:.1f} %<br>"
        "Loan: %{customdata[0]:,.0f} DKK<br>"
        "Down payment: %{customdata[1]:,.0f} DKK<br>"
        "First monthly payment: %{customdata[2]:,.0f} DKK<br>"
        "Net worth: %{y:,.0f} DKK<br>"
        "Status: %{customdata[3]}<extra></extra>",
        # Points at the axis ends show whole.
        "cliponaxis": False,
    }

    def points(status: Status) -> pd.DataFrame:
        return df[df["status"] == status]

    def customdata(points: pd.DataFrame) -> np.ndarray:
        """The hover's values, in the order of the hovertemplate."""
        columns = ["loan_amount", "down_payment", "first_monthly_payment"]
        return np.column_stack([points[columns], points["status"]])

    ok = points(Status.OK)
    shortfall = points(Status.SHORTFALL)
    fig = go.Figure(
        [
            # The line runs through the OK and shortfall points.
            go.Scatter(
                x=x,
                y=df["final_net_worth"],
                mode="lines",
                line={"color": _CURVE_COLOR},
                showlegend=False,
                hoverinfo="skip",
            ),
            go.Scatter(
                x=ok["loan_to_value_ratio"] * 100,
                y=ok["final_net_worth"],
                customdata=customdata(ok),
                mode="markers",
                marker={"color": _CURVE_COLOR},
                name="Net worth",
                **hover,
            ),
            go.Scatter(
                x=shortfall["loan_to_value_ratio"] * 100,
                y=shortfall["final_net_worth"],
                customdata=customdata(shortfall),
                mode="markers",
                marker={
                    "symbol": "circle-open",
                    "size": 10,
                    "color": _SHORTFALL_COLOR,
                },
                name="Shortfall (rough)",
                **hover,
            ),
        ]
    )
    # The same axis for every cell: up to the realkredit limit.
    max_ratio = MAX_LOAN_TO_VALUE_RATIO * 100
    fig.update_layout(
        xaxis_title="Loan-to-value ratio (%)",
        yaxis_title="Net worth (DKK)",
        xaxis_range=[0, max_ratio],
    )
    unaffordable = (df["status"] == Status.UNAFFORDABLE).to_numpy()
    for x0, x1 in _status_bands(x, unaffordable):
        fig.add_vrect(
            x0=x0,
            x1=x1,
            fillcolor=_UNAFFORDABLE_COLOR,
            opacity=0.25,
            line_width=0,
            annotation_text="Cash too low",
            annotation_position="top left",
        )
    if not math.isclose(x[-1], max_ratio):
        fig.add_vrect(
            x0=x[-1],
            x1=max_ratio,
            fillcolor=_ABOVE_LOAN_COLOR,
            opacity=0.2,
            line_width=0,
            annotation_text="Above max loan amount",
            annotation_position="top right",
        )

    # Shortfall values are too rough to compare, as in best_ratio_grid.
    if not ok.empty:
        best = ok.loc[ok["final_net_worth"].idxmax()]
        fig.add_trace(
            go.Scatter(
                x=[float(best["loan_to_value_ratio"]) * 100],
                y=[float(best["final_net_worth"])],
                mode="markers",
                marker={"symbol": "star", "size": 14},
                name="Highest net worth",
                hoverinfo="skip",
                cliponaxis=False,
            )
        )

    st.plotly_chart(fig)


_show_price_appreciation(cfg, cap_loan)
