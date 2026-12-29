import matplotlib.pyplot as plt
import numpy as np
import pytest
from matplotlib.figure import Figure
from matplotlib.legend import Legend
from matplotlib.lines import Line2D
from matplotlib.text import Annotation

from dk_home_financing import plot
from dk_home_financing.config import Config
from dk_home_financing.scenario import Results, calc_results
from dk_home_financing.sequences import PointSequence

# plot: "Plot the home, investment, loan and total values over the years."
# The Results fields of those four values, and their names in the legend.
LEGEND_NAMES = {
    "home_values": "Home value",
    "net_investment_values": "Net investment value",
    "amortized_loan": "Loan value",
    "total_values": "Total value",
}
VALUE_SEQUENCES = list(LEGEND_NAMES)


def _results(cfg: Config) -> Results:
    results = calc_results(cfg)
    assert results is not None
    return results


@pytest.fixture
def results() -> Results:
    # Defaults: no monthly shortfall.
    results = _results(Config())
    assert results.first_shortfall_month is None
    return results


@pytest.fixture
def shortfall_results() -> Results:
    # Net income 25,000 against 20,000 living expenses and the payment on
    # a 5M loan: the funds run short.
    results = _results(Config(init_net_monthly_income=25_000))
    assert results.first_shortfall_month is not None
    return results


def _lines(fig: Figure) -> list[Line2D]:
    return [line for ax in fig.axes for line in ax.get_lines()]


def _legend(fig: Figure) -> Legend:
    legend = fig.axes[0].get_legend()
    assert legend is not None
    return legend


def _legend_names(fig: Figure) -> list[str]:
    return [text.get_text() for text in _legend(fig).get_texts()]


def _lines_named(fig: Figure, name: str) -> list[Line2D]:
    # The lines a reader finds by the name: those drawn in the color shown
    # next to it in the legend.
    legend = _legend(fig)
    handle = legend.legend_handles[_legend_names(fig).index(name)]
    assert isinstance(handle, Line2D)
    return [
        line for line in _lines(fig) if line.get_color() == handle.get_color()
    ]


def _annotations(fig: Figure) -> list[Annotation]:
    return [
        text
        for ax in fig.axes
        for text in ax.texts
        if isinstance(text, Annotation)
    ]


def _dashed_lines(fig: Figure) -> list[Line2D]:
    return [line for line in _lines(fig) if line.get_linestyle() == "--"]


def _draws(line: Line2D, seq: PointSequence) -> bool:
    xs = np.asarray(line.get_xdata(), dtype=float)
    ys = np.asarray(line.get_ydata(), dtype=float)
    return (
        xs.shape == seq.ts.shape
        and bool(np.allclose(xs, seq.ts))
        and bool(np.allclose(ys, seq.values))
    )


# --- The figure --------------------------------------------------------------


def test_plot_returns_a_matplotlib_figure(results: Results) -> None:
    # Signature, and architecture.md: "plotting.plot (matplotlib)".
    assert isinstance(plot(results), Figure)


def test_plot_leaves_no_figure_open_in_pyplot(results: Results) -> None:
    # plot: "The figure is not registered with pyplot".
    fignums_before = plt.get_fignums()
    plot(results)
    assert plt.get_fignums() == fignums_before


def test_plot_draws_all_lines_on_one_axes(results: Results) -> None:
    # plot: "All lines share one axes".
    assert len(plot(results).axes) == 1


def test_plot_has_years_on_the_x_axis_and_dkk_on_the_y_axis(
    results: Results,
) -> None:
    # Only the unit is specified, not the labels' full wording.
    ax = plot(results).axes[0]
    assert "year" in ax.get_xlabel().lower()
    assert "DKK" in ax.get_ylabel()


# --- The value lines ---------------------------------------------------------


@pytest.mark.parametrize("name", VALUE_SEQUENCES)
def test_plot_draws_each_value_under_its_own_name_in_the_legend(
    results: Results, name: str
) -> None:
    # One line per name, its x the sequence's time points (in years) and
    # its y the sequence's values.
    named = _lines_named(plot(results), LEGEND_NAMES[name])
    assert len(named) == 1
    assert _draws(named[0], getattr(results, name))


def test_plot_names_only_the_four_values_without_a_shortfall(
    results: Results,
) -> None:
    # The order of the entries is not specified.
    assert sorted(_legend_names(plot(results))) == sorted(
        LEGEND_NAMES.values()
    )


@pytest.mark.parametrize("name", VALUE_SEQUENCES)
@pytest.mark.parametrize("index", [0, -1], ids=["first", "last"])
def test_plot_labels_the_first_and_last_value_of_each_line(
    results: Results, name: str, index: int
) -> None:
    # plot: "Each line's first and last values are labeled". The label's
    # text format is not specified, so only its position is checked.
    seq = getattr(results, name)
    point = (seq.ts[index], seq.values[index])
    at_point = [
        annotation
        for annotation in _annotations(plot(results))
        if np.allclose(annotation.xy, point)
    ]
    assert len(at_point) == 1


def test_plot_labels_only_the_first_and_last_values(
    results: Results,
) -> None:
    # Two labels for each of the four lines.
    assert len(_annotations(plot(results))) == 2 * len(VALUE_SEQUENCES)


# --- The first shortfall -----------------------------------------------------


def test_plot_has_no_dashed_line_without_a_shortfall(
    results: Results,
) -> None:
    # plot: "a dashed line marks the first shortfall, if any".
    assert _dashed_lines(plot(results)) == []


def test_plot_marks_the_first_shortfall_with_a_dashed_vertical_line(
    shortfall_results: Results,
) -> None:
    # Monthly points are in years (architecture.md, Time series), so month
    # m is at m / 12; a vertical line has that x at both ends.
    month = shortfall_results.first_shortfall_month
    assert month is not None
    dashed = _dashed_lines(plot(shortfall_results))
    assert len(dashed) == 1
    np.testing.assert_allclose(
        np.asarray(dashed[0].get_xdata(), dtype=float), [month / 12] * 2
    )


def test_plot_draws_the_values_also_when_there_is_a_shortfall(
    shortfall_results: Results,
) -> None:
    # The shortfall marker comes in addition to the four value lines.
    lines = _lines(plot(shortfall_results))
    for name in VALUE_SEQUENCES:
        seq = getattr(shortfall_results, name)
        assert sum(_draws(line, seq) for line in lines) == 1
