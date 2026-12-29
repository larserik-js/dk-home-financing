import base64
import json
import re
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest
from streamlit.testing.v1.element_tree import Subheader, Widget

from dk_home_financing import sweep
from dk_home_financing.config import MAX_LOAN_TO_VALUE_RATIO, Config
from dk_home_financing.scenario import calc_results
from dk_home_financing.sweep import (
    Status,
    best_ratio_grid,
    loan_to_value_curve,
)
from dk_home_financing.fields import FIELD_GROUPS, field_choices, is_fraction

APP_PATH = Path(__file__).parents[1] / "streamlit_app.py"
# Seconds per script run. Streamlit's default of 3 s is too short when
# coverage traces the run.
APP_TIMEOUT = 30


# The heatmap sets these per cell.
NOT_IN_SIDEBAR = {"home_price", "home_appreciation_rate"}


@pytest.fixture
def at() -> AppTest:
    return AppTest.from_file(str(APP_PATH), default_timeout=APP_TIMEOUT).run()


def _errors(at: AppTest) -> list[str]:
    return [error.value for error in at.error]


def test_the_app_runs_without_errors_at_the_defaults(at: AppTest) -> None:
    assert not at.exception
    assert not at.error


def test_every_sidebar_field_has_a_widget_with_its_default(
    at: AppTest,
) -> None:
    for name, field in Config.model_fields.items():
        if name in NOT_IN_SIDEBAR:
            continue
        if field_choices(name) is not None:
            assert at.radio(key=name).value == field.default
            continue
        expected = field.default * 100 if is_fraction(name) else field.default
        assert at.number_input(key=name).value == pytest.approx(expected)


def test_the_sidebar_groups_the_fields_as_in_the_cli(at: AppTest) -> None:
    groups: dict[str, list[str]] = {}
    for element in at.sidebar:
        if isinstance(element, Subheader):
            group = groups.setdefault(element.value, [])
        elif (
            isinstance(element, Widget) and element.key in Config.model_fields
        ):
            group.append(element.key)
    # The Home group holds only the heatmap's fields, so it is left out.
    expected = {
        name: [field for field in fields if field not in NOT_IN_SIDEBAR]
        for name, fields in FIELD_GROUPS.items()
    }
    assert groups == {name: f for name, f in expected.items() if f}


def test_every_sidebar_field_has_its_description_as_help(
    at: AppTest,
) -> None:
    for name, field in Config.model_fields.items():
        # The loan amount has its own help text (PRD, Inputs).
        if name in NOT_IN_SIDEBAR | {"loan_amount"}:
            continue
        widget = (
            at.radio(key=name)
            if field_choices(name) is not None
            else at.number_input(key=name)
        )
        assert widget.help == field.description


def test_the_loan_amount_help_says_it_caps_the_loans_only_when_ticked(
    at: AppTest,
) -> None:
    help_text = at.number_input(key="loan_amount").help
    assert "most the household can borrow" in help_text
    assert re.search(r"caps the loans\b.*\bonly\b.*\bticked\b", help_text)


def test_the_heatmap_fields_are_not_in_the_sidebar(at: AppTest) -> None:
    keys = {widget.key for widget in at.sidebar.number_input}
    assert not keys & NOT_IN_SIDEBAR
    assert "Home" not in [header.value for header in at.sidebar.subheader]


def test_rates_are_converted_from_percent(at: AppTest) -> None:
    # -50 % is valid; -50 as a fraction would be below the -100 % floor.
    at.number_input(key="financial_return_rate").set_value(-50).run()
    assert not at.error


def test_an_invalid_field_is_reported_with_its_label(at: AppTest) -> None:
    at.number_input(key="init_cash").set_value(-1).run()
    assert not at.exception
    assert _errors(at) == [
        "Initial cash (DKK): Input should be greater than or equal to 0"
    ]
    assert not at.get("plotly_chart")


def test_a_rate_limit_is_reported_in_percent(at: AppTest) -> None:
    at.number_input(key="financial_return_rate").set_value(-150).run()
    assert _errors(at) == [
        "Investment return (%/year): Input should be greater than -100%"
    ]


def test_each_invalid_field_gets_its_own_message(at: AppTest) -> None:
    at.number_input(key="init_cash").set_value(-1)
    at.number_input(key="financial_return_rate").set_value(-150).run()
    assert _errors(at) == [
        "Initial cash (DKK): Input should be greater than or equal to 0",
        "Investment return (%/year): Input should be greater than -100%",
    ]


def test_a_model_validator_error_is_reported_without_a_label(
    at: AppTest,
) -> None:
    at.number_input(key="interest_only_years").set_value(30).run()
    assert _errors(at) == [
        "the interest-only period must be shorter than the years simulated"
    ]


def _click(at: AppTest, price: float, rate: float) -> None:
    """Click the heatmap cell at a price (M DKK) and rate (%/year)."""
    point = {"x": rate, "y": price, "point_index": [0, 0]}
    at.session_state["heatmap"] = {
        "selection": {
            "points": [point],
            "point_indices": [],
            "box": [],
            "lasso": [],
        }
    }
    at.run()


def _assert_only_a_hint_to_click(at: AppTest) -> None:
    """The heatmap with a hint below it, and no scenario."""
    (hint,) = at.info
    assert "click a cell" in hint.value.lower()
    assert not at.main.subheader
    assert len(at.get("plotly_chart")) == 1


def test_without_a_clicked_cell_a_hint_replaces_the_scenario(
    at: AppTest,
) -> None:
    _assert_only_a_hint_to_click(at)


def test_a_clicked_cell_shows_its_scenario(at: AppTest) -> None:
    _click(at, 7.0, 5.0)
    ratio = _grid(np.array([14]), np.array([5]))[
        "best_loan_to_value_ratio"
    ].iloc[0]
    cfg = Config(
        home_price=7e6, home_appreciation_rate=0.05, loan_amount=ratio * 7e6
    )
    results = calc_results(cfg)
    assert results is not None
    assert at.subheader[0].value == ("Scenario: 7,000,000 DKK at 5.0%/year")
    assert at.markdown[0].value == (
        f"#### Net worth after 30 years: {results.final_net_worth:,.0f} DKK"
    )
    loan = results.realkredit_loan
    # The heatmap's metrics come first.
    metrics = {metric.label: metric.value for metric in at.metric[4:]}
    assert metrics == {
        "Loan principal": f"{loan.init_principal:,.0f} DKK",
        "Down payment": f"{loan.down_payment:,.0f} DKK",
        "Loan fees": f"{loan.fees:,.0f} DKK",
        "Initial investment": f"{results.init_investment:,.0f} DKK",
    }
    # The loan first, then what is left of the cash.
    assert list(metrics) == [
        "Loan principal",
        "Down payment",
        "Loan fees",
        "Initial investment",
    ]
    assert not at.info
    # The heatmap, the scenario's values and the loan-to-value curve.
    assert len(at.get("plotly_chart")) == 3


def test_each_chart_of_a_clicked_cell_has_a_heading(at: AppTest) -> None:
    _click(at, 7.0, 5.0)
    headings = [
        markdown.value
        for markdown in at.markdown
        if markdown.value.startswith("##### ")
    ]
    assert headings == [
        "##### Values over time",
        "##### Net worth per loan-to-value ratio",
    ]


def test_the_scenario_values_stand_out_the_net_worth(at: AppTest) -> None:
    _click(at, 7.0, 5.0)
    ratio = _grid(np.array([14]), np.array([5]))[
        "best_loan_to_value_ratio"
    ].iloc[0]
    results = calc_results(
        Config(
            home_price=7e6,
            home_appreciation_rate=0.05,
            loan_amount=ratio * 7e6,
        )
    )
    assert results is not None
    # The heatmap, the scenario's values, the curve.
    spec = json.loads(at.get("plotly_chart")[1].proto.spec)
    traces = {trace["name"]: trace for trace in spec["data"]}
    assert list(traces) == [
        "Home value",
        "Investments",
        "Remaining loan",
        "Net worth",
    ]
    for name, values in [
        ("Home value", results.home_values),
        ("Investments", results.net_investment_values),
        ("Remaining loan", results.amortized_loan),
        ("Net worth", results.total_values),
    ]:
        np.testing.assert_allclose(_array(traces[name]["x"]), values.ts)
        np.testing.assert_allclose(_array(traces[name]["y"]), values.values)
    net_worth = traces["Net worth"]
    assert net_worth["line"]["width"] > traces["Home value"]["line"]["width"]
    # A dot on the final value only.
    sizes = _array(net_worth["marker"]["size"])
    assert sizes[-1] > 0
    assert not sizes[:-1].any()


def test_a_clicked_blank_cell_shows_a_message_and_only_its_curve(
    at: AppTest,
) -> None:
    # At 13M, some ratios are affordable, but all of them have shortfalls.
    status = _grid(np.array([26]), np.array([5]))["status"].iloc[0]
    assert status == Status.SHORTFALL
    _click(at, 13.0, 5.0)
    (message,) = [e.value for e in at.info] + [e.value for e in at.warning]
    assert "without a shortfall" in message
    assert [markdown.value for markdown in at.markdown] == [
        "##### Net worth per loan-to-value ratio"
    ]
    # Only the heatmap's metrics, and the heatmap and the curve.
    assert len(at.metric) == 4
    assert len(at.get("plotly_chart")) == 2


def test_the_curve_of_a_blank_cell_marks_no_best_ratio(at: AppTest) -> None:
    _click(at, 13.0, 5.0)
    # A cell with a best ratio has a fourth trace, the star.
    _, ok_points, shortfall_points = _curve(at)["data"]
    assert _array(ok_points["x"]).size == 0
    assert _array(shortfall_points["x"]).size > 0


def test_a_clicked_cell_outside_the_ranges_gives_only_the_hint(
    at: AppTest,
) -> None:
    _click(at, 7.0, 5.0)
    at.slider(key="rate_range").set_value((2.0, 4.0)).run()
    _assert_only_a_hint_to_click(at)


def _clear_selection(at: AppTest) -> None:
    """What Streamlit does when the heatmap's figure changes."""
    at.session_state["heatmap"] = {
        "selection": {
            "points": [],
            "point_indices": [],
            "box": [],
            "lasso": [],
        }
    }


def test_the_clicked_cell_stays_when_an_input_changes(at: AppTest) -> None:
    _click(at, 7.0, 5.0)
    _clear_selection(at)
    at.number_input(key="init_cash").set_value(6e6).run()
    assert at.subheader[0].value == "Scenario: 7,000,000 DKK at 5.0%/year"
    assert len(at.get("plotly_chart")) == 3


def test_the_clicked_cell_returns_with_its_range(at: AppTest) -> None:
    _click(at, 7.0, 5.0)
    _clear_selection(at)
    at.slider(key="rate_range").set_value((2.0, 4.0)).run()
    at.slider(key="rate_range").set_value((2.0, 8.0)).run()
    assert at.subheader[0].value == "Scenario: 7,000,000 DKK at 5.0%/year"


def test_a_new_click_replaces_the_kept_cell(at: AppTest) -> None:
    _click(at, 7.0, 5.0)
    _click(at, 8.0, 6.0)
    assert at.subheader[0].value == "Scenario: 8,000,000 DKK at 6.0%/year"


def test_the_app_has_no_tabs(at: AppTest) -> None:
    # The scenario shows below the heatmap (PRD, Detail), not in a tab.
    assert not at.tabs


def _grid(
    prices: np.ndarray,
    rates: np.ndarray,
    base: Config | None = None,
    cap_loan: bool = False,
) -> pd.DataFrame:
    """The heatmap's grid: steps of 0.5M DKK, 1 % and 5 % ratios."""
    base = base or Config()
    # Uncapped, a max loan at the realkredit limit of the highest price
    # lets every cell's ratios reach that limit.
    max_loan = (
        base.loan_amount
        if cap_loan
        else MAX_LOAN_TO_VALUE_RATIO * prices.max() * 5e5
    )
    return best_ratio_grid(
        base, prices * 5e5, rates * 0.01, max_loan, step=0.05
    )


def _uncapped_curve(cfg: Config) -> pd.DataFrame:
    """A cell's loan-to-value curve with the loan box unticked."""
    max_loan = MAX_LOAN_TO_VALUE_RATIO * cfg.home_price
    return loan_to_value_curve(cfg, max_loan, step=0.05)


def test_the_loan_cap_is_off_by_default(at: AppTest) -> None:
    assert at.checkbox(key="cap_loan").value is False
    assert at.number_input(key="loan_amount").label == "Max loan amount (DKK)"


@pytest.mark.parametrize("cap_loan", [True, False])
def test_the_max_loan_amount_caps_the_heatmap_only_when_ticked(
    at: AppTest, cap_loan: bool
) -> None:
    at.slider(key="price_range").set_value((6.0, 8.0))
    at.slider(key="rate_range").set_value((4.0, 6.0))
    at.checkbox(key="cap_loan").set_value(cap_loan)
    # 3M is 37.5-50 % of these prices, so a cap would bind everywhere.
    at.number_input(key="loan_amount").set_value(3e6).run()
    prices, rates = np.arange(12, 17), np.arange(4, 7)
    base = Config(loan_amount=3e6)
    capped = _grid(prices, rates, base=base, cap_loan=True)
    uncapped = _grid(prices, rates, base=base)
    # The cap changes the outcome, so the two cases differ.
    assert capped["final_net_worth"].max() != pytest.approx(
        uncapped["final_net_worth"].max()
    )
    grid = capped if cap_loan else uncapped
    best = grid.loc[grid["final_net_worth"].idxmax()]
    metrics = {metric.label: metric.value for metric in at.metric}
    assert (
        metrics["Highest net worth"] == f"{best['final_net_worth']:,.0f} DKK"
    )
    assert metrics["At loan-to-value"] == (
        f"{best['best_loan_to_value_ratio']:.0%}"
    )


def test_the_max_loan_amount_may_be_above_80_percent_of_the_prices(
    at: AppTest,
) -> None:
    # 20M is twice the default home price of 10M (PRD, Inputs: the most
    # the household can borrow, not a scenario's loan).
    at.checkbox(key="cap_loan").check()
    at.number_input(key="loan_amount").set_value(20e6).run()
    assert not at.exception
    assert not at.error


def test_a_negative_max_loan_amount_is_reported_with_its_label(
    at: AppTest,
) -> None:
    at.number_input(key="loan_amount").set_value(-1).run()
    assert not at.exception
    assert _errors(at) == [
        "Max loan amount (DKK): Input should be greater than or equal to 0"
    ]


def test_the_heatmap_states_the_highest_net_worth(at: AppTest) -> None:
    at.slider(key="price_range").set_value((6.0, 8.0))
    at.slider(key="rate_range").set_value((4.0, 6.0)).run()
    grid = _grid(np.arange(12, 17), np.arange(4, 7))
    best = grid.loc[grid["final_net_worth"].idxmax()]
    metrics = {metric.label: metric.value for metric in at.metric}
    assert metrics == {
        "Highest net worth": f"{best['final_net_worth']:,.0f} DKK",
        "At home price": f"{best['home_price']:,.0f} DKK",
        "At appreciation": f"{best['home_appreciation_rate']:.1%}/year",
        "At loan-to-value": f"{best['best_loan_to_value_ratio']:.0%}",
    }
    assert len(at.get("plotly_chart")) == 1


def test_the_heatmap_shows_the_net_worth_at_the_best_ratio(
    at: AppTest,
) -> None:
    at.slider(key="price_range").set_value((10.5, 11.5))
    at.slider(key="rate_range").set_value((4.0, 6.0)).run()
    grid = _grid(np.arange(21, 24), np.arange(4, 7))
    # The ranges hold blank cells, too.
    assert grid["final_net_worth"].isna().any()
    assert grid["final_net_worth"].notna().any()
    assert not at.warning
    chart = at.get("plotly_chart")[0]
    heatmap = json.loads(chart.proto.spec)["data"][0]
    np.testing.assert_allclose(_array(heatmap["x"]), [4.0, 5.0, 6.0])
    np.testing.assert_allclose(_array(heatmap["y"]), [10.5, 11.0, 11.5])

    # Rows: prices; columns: rates.
    def pivot(column: str) -> np.ndarray:
        return grid.pivot(
            index="home_price",
            columns="home_appreciation_rate",
            values=column,
        ).to_numpy()

    np.testing.assert_allclose(_array(heatmap["z"]), pivot("final_net_worth"))
    expected_text = [
        ["" if np.isnan(r) else f"{r * 100:.0f}%" for r in row]
        for row in pivot("best_loan_to_value_ratio")
    ]
    assert heatmap["text"] == expected_text


def test_the_heatmap_cells_lie_inside_the_ranges(at: AppTest) -> None:
    at.slider(key="price_range").set_value((6.2, 7.4))
    at.slider(key="rate_range").set_value((3.5, 5.5)).run()
    chart = at.get("plotly_chart")[0]
    heatmap = json.loads(chart.proto.spec)["data"][0]
    np.testing.assert_allclose(_array(heatmap["x"]), [4.0, 5.0])
    np.testing.assert_allclose(_array(heatmap["y"]), [6.5, 7.0])


def test_every_heatmap_cell_has_a_clickable_center(at: AppTest) -> None:
    at.slider(key="price_range").set_value((6.0, 7.0))
    at.slider(key="rate_range").set_value((4.0, 5.0)).run()
    chart = at.get("plotly_chart")[0]
    centers = json.loads(chart.proto.spec)["data"][1]
    assert centers["type"] == "scatter"
    # One center per cell: rates (x) vary fastest, as in the grid.
    np.testing.assert_allclose(_array(centers["x"]), [4.0, 5.0] * 3)
    np.testing.assert_allclose(
        _array(centers["y"]), np.repeat([6.0, 6.5, 7.0], 2)
    )


def _hover_field(trace: dict[str, Any], label: str) -> np.ndarray:
    """The values a trace's hover shows after `label`."""
    match = re.search(
        re.escape(label) + r": %\{(x|y|customdata\[(\d+)\])",
        trace["hovertemplate"],
    )
    assert match, f"no hover field {label!r}"
    if match[2] is None:
        return _array(trace[match[1]])
    return np.array([row[int(match[2])] for row in trace["customdata"]])


def test_hovering_a_cell_shows_its_values_and_status(at: AppTest) -> None:
    at.slider(key="price_range").set_value((11.0, 11.5))
    at.slider(key="rate_range").set_value((4.0, 5.0)).run()
    grid = _grid(np.arange(22, 24), np.arange(4, 6))
    # An OK cell and a blank one.
    assert set(grid["status"]) == {Status.OK, Status.SHORTFALL}
    chart = at.get("plotly_chart")[0]
    centers = json.loads(chart.proto.spec)["data"][1]
    np.testing.assert_allclose(
        _hover_field(centers, "Home price"), grid["home_price"] / 1e6
    )
    np.testing.assert_allclose(
        _hover_field(centers, "Appreciation"),
        grid["home_appreciation_rate"] * 100,
    )
    np.testing.assert_allclose(
        _hover_field(centers, "Net worth").astype(float),
        grid["final_net_worth"],
    )
    np.testing.assert_allclose(
        _hover_field(centers, "Best loan-to-value").astype(float),
        grid["best_loan_to_value_ratio"] * 100,
    )
    assert list(_hover_field(centers, "Status")) == list(grid["status"])


def test_the_heatmap_marks_the_best_price_per_rate(at: AppTest) -> None:
    at.slider(key="price_range").set_value((6.0, 10.0))
    at.slider(key="rate_range").set_value((2.0, 8.0)).run()
    grid = _grid(np.arange(12, 21), np.arange(2, 9))
    best = grid.loc[
        grid.dropna()
        .groupby("home_appreciation_rate")["final_net_worth"]
        .idxmax()
    ]
    # Here, low rates favor cheap homes and high rates dear ones.
    assert best["home_price"].nunique() > 1
    chart = at.get("plotly_chart")[0]
    markers = json.loads(chart.proto.spec)["data"][2]
    np.testing.assert_allclose(
        _array(markers["x"]), best["home_appreciation_rate"] * 100
    )
    np.testing.assert_allclose(_array(markers["y"]), best["home_price"] / 1e6)


@pytest.mark.parametrize(
    ("rate_range", "new_cells"),
    [
        ((2.0, 4.0), 0),  # Narrower: every cell is cached.
        ((2.0, 10.0), 17 * 2),  # Wider: 17 prices at the new 9 and 10 %.
    ],
)
def test_the_heatmap_calculates_only_new_cells(
    monkeypatch: pytest.MonkeyPatch,
    rate_range: tuple[float, float],
    new_cells: int,
) -> None:
    st.cache_data.clear()
    at = AppTest.from_file(
        str(APP_PATH), default_timeout=APP_TIMEOUT
    ).run()  # Rates 2-8 %.
    calls = []

    def counting_grid(*args: Any, **kwargs: Any) -> pd.DataFrame:
        calls.append(args)
        return best_ratio_grid(*args, **kwargs)

    # The app imports the name on each run, so it gets the patched one.
    monkeypatch.setattr(sweep, "best_ratio_grid", counting_grid)
    at.slider(key="rate_range").set_value(rate_range).run()
    assert len(calls) == new_cells
    assert len(at.get("plotly_chart")) == 1


def test_ranges_without_a_cell_give_a_warning_and_no_heatmap(
    at: AppTest,
) -> None:
    at.slider(key="price_range").set_value((6.1, 6.4)).run()
    (warning,) = at.warning
    # How far apart the cells are.
    assert "0.5M DKK" in warning.value
    assert "1%/year" in warning.value
    assert not at.get("plotly_chart")
    assert not at.info
    assert not at.main.subheader


def test_only_blank_cells_give_a_warning_and_a_heatmap_without_metrics(
    at: AppTest,
) -> None:
    # The loan is at most 80 % of the price, so even the cheapest home
    # needs a down payment of 5M. The fees of its 20M loan (about 0.2M)
    # bring that above the 5.1M of cash.
    at.slider(key="price_range").set_value((25.0, 30.0)).run()
    assert len(at.warning) == 1
    assert not at.metric
    (chart,) = at.get("plotly_chart")
    heatmap = json.loads(chart.proto.spec)["data"][0]
    assert heatmap["type"] == "heatmap"
    assert np.isnan(_array(heatmap["z"]).astype(float)).all()


def _curve(at: AppTest) -> dict[str, Any]:
    """The loan-to-value curve's Plotly spec (the last chart)."""
    charts = at.get("plotly_chart")
    assert len(charts) >= 2
    spec: dict[str, Any] = json.loads(charts[-1].proto.spec)
    return spec


def test_a_clicked_cell_shows_its_loan_to_value_curve(at: AppTest) -> None:
    _click(at, 7.0, 5.0)
    curve = _uncapped_curve(
        Config(home_price=7e6, home_appreciation_rate=0.05)
    )
    ok = curve[curve["status"] == Status.OK]
    best = ok.loc[ok["final_net_worth"].idxmax()]
    # The heatmap's 4 metrics and the scenario's 4; the curve has none.
    assert len(at.metric) == 8
    spec = _curve(at)
    line, ok_points, shortfall, star = spec["data"]
    np.testing.assert_allclose(
        _array(line["x"]), curve["loan_to_value_ratio"] * 100
    )
    np.testing.assert_allclose(
        _array(ok_points["x"]), ok["loan_to_value_ratio"] * 100
    )
    assert _array(shortfall["x"]).size == 0
    np.testing.assert_allclose(
        _array(star["x"]), [best["loan_to_value_ratio"] * 100]
    )
    np.testing.assert_allclose(_array(star["y"]), [best["final_net_worth"]])


def test_hovering_a_ratio_shows_its_values(at: AppTest) -> None:
    # 20,000 a month after expenses pays the small loans, not the large.
    at.number_input(key="init_net_monthly_income").set_value(40_000).run()
    _click(at, 7.0, 5.0)
    curve = _uncapped_curve(
        Config(
            home_price=7e6,
            home_appreciation_rate=0.05,
            init_net_monthly_income=40_000,
        )
    )
    traces = _curve(at)["data"][1:3]
    for trace, status in zip(traces, [Status.OK, Status.SHORTFALL]):
        points = curve[curve["status"] == status]
        assert not points.empty
        for label, expected in {
            "Loan-to-value": points["loan_to_value_ratio"] * 100,
            "Loan": points["loan_amount"],
            "Down payment": points["down_payment"],
            "First monthly payment": points["first_monthly_payment"],
            "Net worth": points["final_net_worth"],
        }.items():
            np.testing.assert_allclose(
                _hover_field(trace, label).astype(float),
                expected,
                err_msg=label,
            )
        assert list(_hover_field(trace, "Status")) == list(points["status"])


def test_the_loan_to_value_axis_is_fixed(at: AppTest) -> None:
    _click(at, 7.0, 5.0)
    assert _curve(at)["layout"]["xaxis"]["range"] == [0, 80]


def _bands(at: AppTest) -> tuple[list[tuple[float, float]], list[str]]:
    """The curve's bands and their labels."""
    layout = _curve(at)["layout"]
    bands = [(shape["x0"], shape["x1"]) for shape in layout["shapes"]]
    return bands, [a["text"] for a in layout["annotations"]]


def test_the_loan_to_value_curve_shades_the_unaffordable_ratios(
    at: AppTest,
) -> None:
    # Up to 25 % the cash does not cover the down payment and fees.
    _click(at, 7.0, 5.0)
    bands, labels = _bands(at)
    np.testing.assert_allclose(bands, [(0, 27.5)])
    assert labels == ["Cash too low"]


def test_the_loan_to_value_curve_shades_the_ratios_above_the_cap(
    at: AppTest,
) -> None:
    # The 5M max loan amount is 71.4 % of the price.
    _click(at, 7.0, 5.0)
    at.checkbox(key="cap_loan").check().run()
    bands, labels = _bands(at)
    np.testing.assert_allclose(bands, [(0, 27.5), (5 / 7 * 100, 80)])
    assert labels == ["Cash too low", "Above max loan amount"]
    # The caption tells the bands apart by color.
    shapes = _curve(at)["layout"]["shapes"]
    unaffordable, above_loan = (shape["fillcolor"] for shape in shapes)
    assert "grey" in unaffordable
    assert "purple" in above_loan


def test_the_loan_to_value_curve_marks_shortfalls(at: AppTest) -> None:
    # Income too low to cover any payment: every ratio has a shortfall.
    at.number_input(key="init_net_monthly_income").set_value(0).run()
    _click(at, 7.0, 5.0)
    curve = _uncapped_curve(
        Config(
            home_price=7e6,
            home_appreciation_rate=0.05,
            init_net_monthly_income=0,
        )
    )
    shortfall = curve[curve["status"] == Status.SHORTFALL]
    assert not shortfall.empty
    _, ok_points, shortfall_points = _curve(at)["data"]
    assert _array(ok_points["x"]).size == 0
    np.testing.assert_allclose(
        _array(shortfall_points["x"]), shortfall["loan_to_value_ratio"] * 100
    )
    # Hollow orange circles, as the caption says.
    assert shortfall_points["marker"]["symbol"] == "circle-open"
    assert "orange" in shortfall_points["marker"]["color"]


def _array(value: Any) -> np.ndarray:
    """A Plotly array, which the JSON spec may encode as base64 bytes."""
    if isinstance(value, dict):
        array = np.frombuffer(
            base64.b64decode(value["bdata"]), dtype=value["dtype"]
        )
        # 2D arrays carry their shape, e.g. "7, 17".
        if "shape" in value:
            shape = [int(n) for n in value["shape"].split(",")]
            array = array.reshape(shape)
        return array
    return np.asarray(value)
