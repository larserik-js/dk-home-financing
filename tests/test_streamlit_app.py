import base64
import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from streamlit.testing.v1 import AppTest

from dk_home_financing.config import Config
from dk_home_financing.scenario import calc_results
from dk_home_financing.sweep import (
    Status,
    best_ratio_grid,
    loan_to_value_curve,
    price_appreciation_grid,
)
from dk_home_financing.fields import field_choices, is_fraction

APP_PATH = Path(__file__).parents[1] / "streamlit_app.py"


@pytest.fixture
def at() -> AppTest:
    return AppTest.from_file(str(APP_PATH)).run()


def _errors(at: AppTest) -> list[str]:
    return [error.value for error in at.error]


def test_app_runs_without_errors_and_shows_the_plot(at: AppTest) -> None:
    assert not at.exception
    assert not at.error
    assert at.title[0].value == "Danish home financing"
    # st.pyplot renders the figure as an image.
    assert len(at.get("image")) == 1


def test_every_config_field_has_a_widget_with_its_default(
    at: AppTest,
) -> None:
    for name, field in Config.model_fields.items():
        if field_choices(name) is not None:
            assert at.radio(key=name).value == field.default
            continue
        expected = field.default * 100 if is_fraction(name) else field.default
        assert at.number_input(key=name).value == pytest.approx(expected)


def test_rates_are_converted_from_percent(at: AppTest) -> None:
    # -50 % is valid; -50 as a fraction would be below the -100 % floor.
    at.number_input(key="home_appreciation_rate").set_value(-50).run()
    assert not at.error


def test_an_invalid_field_is_reported_with_its_label(at: AppTest) -> None:
    at.number_input(key="home_price").set_value(0).run()
    assert not at.exception
    assert _errors(at) == ["Home price (DKK): Input should be greater than 0"]
    assert not at.get("image")


def test_a_rate_limit_is_reported_in_percent(at: AppTest) -> None:
    at.number_input(key="home_appreciation_rate").set_value(-150).run()
    assert _errors(at) == [
        "Home appreciation (%/year): Input should be greater than -100%"
    ]


def test_a_model_validator_error_is_reported_without_a_label(
    at: AppTest,
) -> None:
    at.number_input(key="interest_only_years").set_value(30).run()
    assert _errors(at) == [
        "the interest-only period must be shorter than the years simulated"
    ]


def test_an_unaffordable_home_is_reported(at: AppTest) -> None:
    at.number_input(key="init_cash").set_value(0).run()
    assert _errors(at) == [
        "Not affordable: the cash does not cover the down payment and fees."
    ]
    assert not at.get("image")


def test_the_summary_shows_the_key_figures(at: AppTest) -> None:
    results = calc_results(Config())
    assert results is not None
    scenario_tab = at.tabs[1]
    metrics = {metric.label: metric.value for metric in scenario_tab.metric}
    assert metrics["Net worth after 30 years"] == (
        f"{results.final_net_worth:,.0f} DKK"
    )
    assert metrics["First monthly payment"] == (
        f"{results.first_monthly_payment:,.0f} DKK"
    )
    assert list(metrics) == [
        "Net worth after 30 years",
        "First monthly payment",
        "Initial investment",
        "Loan principal",
        "Down payment",
        "Loan fees",
    ]
    assert not at.warning


def test_a_shortfall_shows_a_warning(at: AppTest) -> None:
    # Income too low to cover the payment: the shortfall starts in month 1.
    at.number_input(key="init_net_monthly_income").set_value(25_000).run()
    assert [warning.value for warning in at.tabs[1].warning] == [
        "The monthly funds go negative from month 1 (year 1); later values"
        " are rough."
    ]


def test_the_app_has_a_scenario_a_heatmap_and_a_loan_to_value_tab(
    at: AppTest,
) -> None:
    assert [tab.label for tab in at.tabs] == [
        "Price × appreciation",
        "Scenario",
        "Loan-to-value",
        "Best loan-to-value",
    ]


def test_the_heatmap_tab_states_the_highest_net_worth(at: AppTest) -> None:
    at.slider(key="price_range").set_value((6.0, 10.0))
    at.slider(key="rate_range").set_value((2.0, 8.0)).run()
    # One cell per slider step: 100,000 DKK and 0.5 %.
    grid = price_appreciation_grid(
        Config(),
        np.arange(60, 101) * 1e5,
        np.arange(4, 17) * 0.005,
    )
    best = grid.loc[grid["final_net_worth"].idxmax()]
    price_tab = at.tabs[0]
    metrics = {metric.label: metric.value for metric in price_tab.metric}
    assert metrics == {
        "Highest net worth": f"{best['final_net_worth']:,.0f} DKK",
        "At home price": f"{best['home_price']:,.0f} DKK",
        "At appreciation": f"{best['home_appreciation_rate']:.1%}/year",
    }
    assert len(price_tab.get("plotly_chart")) == 1


def test_the_heatmap_tab_warns_when_nothing_is_possible(at: AppTest) -> None:
    # With the 5M loan, every home up to 6M is above the 80 % limit.
    at.slider(key="price_range").set_value((1.0, 6.0)).run()
    price_tab = at.tabs[0]
    assert [warning.value for warning in price_tab.warning] == [
        "No combination in these ranges is possible."
    ]
    assert not price_tab.metric


def test_an_unaffordable_scenario_still_shows_the_heatmap(
    at: AppTest,
) -> None:
    at.number_input(key="home_price").set_value(13e6).run()
    assert _errors(at) == [
        "Not affordable: the cash does not cover the down payment and fees."
    ]
    assert len(at.tabs[0].get("plotly_chart")) == 1


def test_the_loan_to_value_tab_states_the_highest_net_worth(
    at: AppTest,
) -> None:
    curve = loan_to_value_curve(Config())
    ok = curve[curve["status"] == Status.OK]
    best = ok.loc[ok["final_net_worth"].idxmax()]
    ltv_tab = at.tabs[2]
    metrics = {metric.label: metric.value for metric in ltv_tab.metric}
    assert metrics == {
        "Highest net worth": f"{best['final_net_worth']:,.0f} DKK",
        "At loan-to-value": f"{best['loan_to_value_ratio']:.1%}",
        "At loan amount": f"{best['loan_amount']:,.0f} DKK",
    }
    assert len(ltv_tab.get("plotly_chart")) == 1


def test_the_loan_to_value_tab_warns_without_an_ok_ratio(
    at: AppTest,
) -> None:
    # Income too low to cover any payment: every ratio has a shortfall.
    at.number_input(key="init_net_monthly_income").set_value(0).run()
    ltv_tab = at.tabs[2]
    assert [warning.value for warning in ltv_tab.warning] == [
        "No loan-to-value ratio is possible without a shortfall."
    ]
    assert not ltv_tab.metric
    assert len(ltv_tab.get("plotly_chart")) == 1


def test_the_heatmap_has_one_cell_per_slider_step(at: AppTest) -> None:
    at.slider(key="price_range").set_value((6.0, 6.3))
    at.slider(key="rate_range").set_value((2.0, 3.0)).run()
    chart = at.tabs[0].get("plotly_chart")[0]
    heatmap = json.loads(chart.proto.spec)["data"][0]
    np.testing.assert_allclose(_array(heatmap["x"]), [2.0, 2.5, 3.0])
    np.testing.assert_allclose(_array(heatmap["y"]), [6.0, 6.1, 6.2, 6.3])


def test_the_heatmap_marks_the_best_price_per_rate(at: AppTest) -> None:
    at.slider(key="price_range").set_value((6.0, 10.0))
    at.slider(key="rate_range").set_value((4.0, 6.0)).run()
    grid = price_appreciation_grid(
        Config(),
        np.arange(60, 101) * 1e5,
        np.arange(8, 13) * 0.005,
    )
    best = grid.loc[
        grid.dropna()
        .groupby("home_appreciation_rate")["final_net_worth"]
        .idxmax()
    ]
    # Here, low rates favor cheap homes and high rates dear ones.
    assert best["home_price"].nunique() > 1
    chart = at.tabs[0].get("plotly_chart")[0]
    markers = json.loads(chart.proto.spec)["data"][1]
    np.testing.assert_allclose(
        _array(markers["x"]), best["home_appreciation_rate"] * 100
    )
    np.testing.assert_allclose(_array(markers["y"]), best["home_price"] / 1e6)


def test_the_best_ratio_tab_colors_by_the_best_ratio(at: AppTest) -> None:
    at.slider(key="best_price_range").set_value((6.0, 8.0))
    at.slider(key="best_rate_range").set_value((4.0, 6.0)).run()
    # Steps of 0.5M DKK, 1 % and 5 % ratios.
    grid = best_ratio_grid(
        Config(),
        np.arange(12, 17) * 5e5,
        np.arange(4, 7) * 0.01,
        step=0.05,
    )
    best_tab = at.tabs[3]
    assert not best_tab.warning
    chart = best_tab.get("plotly_chart")[0]
    heatmap = json.loads(chart.proto.spec)["data"][0]
    np.testing.assert_allclose(_array(heatmap["x"]), [4.0, 5.0, 6.0])
    np.testing.assert_allclose(_array(heatmap["y"]), [6.0, 6.5, 7.0, 7.5, 8.0])
    # Rows: prices; columns: rates.
    ratios = grid.pivot(
        index="home_price",
        columns="home_appreciation_rate",
        values="best_loan_to_value_ratio",
    ).to_numpy()
    np.testing.assert_allclose(_array(heatmap["z"]), ratios * 100)
    values = grid.pivot(
        index="home_price",
        columns="home_appreciation_rate",
        values="final_net_worth",
    ).to_numpy()
    expected_text = [
        ["" if np.isnan(v) else f"{v / 1e6:.0f}M" for v in row]
        for row in values
    ]
    assert heatmap["text"] == expected_text


@pytest.mark.parametrize(
    ("changed", "twin"),
    [
        ("price_range", "best_price_range"),
        ("rate_range", "best_rate_range"),
        ("best_price_range", "price_range"),
        ("best_rate_range", "rate_range"),
    ],
)
def test_the_heatmap_tabs_share_their_ranges(
    at: AppTest, changed: str, twin: str
) -> None:
    at.slider(key=changed).set_value((6.0, 7.5)).run()
    assert at.slider(key=twin).value == (6.0, 7.5)


def test_the_best_ratio_cells_lie_inside_the_ranges(at: AppTest) -> None:
    at.slider(key="price_range").set_value((6.2, 7.4))
    at.slider(key="rate_range").set_value((3.5, 5.5)).run()
    chart = at.tabs[3].get("plotly_chart")[0]
    heatmap = json.loads(chart.proto.spec)["data"][0]
    np.testing.assert_allclose(_array(heatmap["x"]), [4.0, 5.0])
    np.testing.assert_allclose(_array(heatmap["y"]), [6.5, 7.0])


def test_the_best_ratio_tab_warns_when_the_ranges_hold_no_cell(
    at: AppTest,
) -> None:
    at.slider(key="price_range").set_value((6.1, 6.4)).run()
    best_tab = at.tabs[3]
    assert [warning.value for warning in best_tab.warning] == [
        "The ranges hold no grid cell: this tab uses steps of 0.5M DKK"
        " and 1%/year."
    ]
    assert not best_tab.get("plotly_chart")


def test_the_best_ratio_tab_warns_when_nothing_is_possible(
    at: AppTest,
) -> None:
    # The loan is at most 5M, so the cash cannot cover these homes.
    at.slider(key="best_price_range").set_value((25.0, 30.0)).run()
    assert [warning.value for warning in at.tabs[3].warning] == [
        "No combination in these ranges has a ratio without a shortfall."
    ]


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
