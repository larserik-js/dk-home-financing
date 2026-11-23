import matplotlib.pyplot as plt
import numpy as np
import pytest
from matplotlib.figure import Figure

from dk_home_financing import plotting
from dk_home_financing.config import Config
from dk_home_financing.scenario import calc_results


@pytest.fixture
def fig() -> Figure:
    results = calc_results(Config())
    assert results is not None
    return plotting.plot(results)


def test_plot_leaves_no_figure_open_in_pyplot(fig: Figure) -> None:
    assert plt.get_fignums() == []


def test_plot_returns_a_figure_with_one_axes(fig: Figure) -> None:
    assert isinstance(fig, Figure)
    assert len(fig.axes) == 1


def test_plot_draws_one_line_per_value_sequence(fig: Figure) -> None:
    labels = [line.get_label() for line in fig.axes[0].get_lines()]
    assert labels == [
        "Home value",
        "Net investment value",
        "Loan value",
        "Total value",
    ]


def test_plot_marks_the_first_shortfall_month() -> None:
    # Income too low to cover the payment: the shortfall starts in month 1.
    results = calc_results(Config(init_net_monthly_income=25_000))
    assert results is not None
    fig = plotting.plot(results)
    shortfall_lines = [
        line
        for line in fig.axes[0].get_lines()
        if line.get_label() == "First shortfall"
    ]
    assert len(shortfall_lines) == 1
    np.testing.assert_allclose(
        np.asarray(shortfall_lines[0].get_xdata(), dtype=float), 1 / 12
    )
