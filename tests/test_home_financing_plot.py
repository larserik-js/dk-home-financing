from collections.abc import Iterator

import matplotlib
import matplotlib.pyplot as plt
import pytest
from matplotlib.figure import Figure

from dk_home_financing import home_financing
from dk_home_financing.home_financing import Config, calc_results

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
