from collections.abc import Iterator

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pytest
from matplotlib.figure import Figure

from dk_home_financing import home_financing
from dk_home_financing.config import Config
from dk_home_financing.home_financing import calc_results

matplotlib.use("Agg")


@pytest.fixture
def fig() -> Iterator[Figure]:
    results = calc_results(Config())
    assert results is not None
    fig = home_financing.plot(results)
    yield fig
    plt.close(fig)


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
    fig = home_financing.plot(results)
    shortfall_lines = [
        line
        for line in fig.axes[0].get_lines()
        if line.get_label() == "First shortfall"
    ]
    plt.close(fig)
    assert len(shortfall_lines) == 1
    np.testing.assert_allclose(
        np.asarray(shortfall_lines[0].get_xdata(), dtype=float), 1 / 12
    )
