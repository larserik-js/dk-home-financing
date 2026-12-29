"""Plot of a scenario's values over time."""

from matplotlib.axes import Axes
from matplotlib.figure import Figure

from .scenario import Results
from .sequences import (
    MonthlySequence,
    PointSequence,
    TotalValues,
    YearlySequence,
)


class _Artist:
    label: str
    color: str

    def __init__(self, point_seq: PointSequence) -> None:
        self.point_seq = point_seq
        self.marker = self._get_marker()

    def _get_marker(self) -> str | None:
        if isinstance(self.point_seq, MonthlySequence):
            marker = None
        elif isinstance(self.point_seq, YearlySequence):
            marker = "x"
        elif isinstance(self.point_seq, TotalValues):
            marker = None
        else:
            raise ValueError(f"point_seq of type {self.point_seq}")
        return marker


class _HomeValuesArtist(_Artist):
    def __init__(self, point_seq: PointSequence) -> None:
        super().__init__(point_seq)
        self.label = "Home value"
        self.color = "blue"


class _NetFinancialValuesArtist(_Artist):
    def __init__(self, point_seq: PointSequence) -> None:
        super().__init__(point_seq)
        self.label = "Net investment value"
        self.color = "red"


class _TotalValuesArtist(_Artist):
    def __init__(self, point_seq: PointSequence) -> None:
        super().__init__(point_seq)
        self.label = "Total value"
        self.color = "k"


class _LoanValuesArtist(_Artist):
    def __init__(self, point_seq: PointSequence) -> None:
        super().__init__(point_seq)
        self.label = "Loan value"
        self.color = "orange"


def _plot_and_annotate(ax: Axes, artist: _Artist) -> None:
    point_seq = artist.point_seq
    ts = point_seq.ts
    values = point_seq.values

    ax.plot(
        ts,
        values,
        marker=artist.marker,
        color=artist.color,
        label=artist.label,
    )

    for i in range(2):
        array_idx = 0 - i
        point = (ts[array_idx], values[array_idx])
        ax.scatter(*point, color=artist.color)
        ax.annotate(
            f"{values[array_idx]:.0f}",
            point,
            textcoords="offset points",
            xytext=(0, 10),
            ha="center",
            color=artist.color,
        )


def _plot_and_format(ax: Axes, artists: list[_Artist]) -> None:
    for artist in artists:
        _plot_and_annotate(ax, artist)

    ax.set_xlabel("Years")
    ax.set_ylabel("Amount (DKK)")
    ax.legend()


def plot(results: Results) -> Figure:
    """Plot the home, investment, loan and total values over the years.

    All lines share one axes, with years on the x-axis and DKK on the
    y-axis. The legend names them "Home value", "Net investment value",
    "Loan value" and "Total value".

    Each line's first and last values are labeled; a dashed line marks
    the first shortfall, if any. The figure is not registered with
    pyplot, so nothing needs to close it.
    """
    # A bare Figure, not pyplot: pyplot keeps every figure it creates in a
    # global registry until closed, which a long-running server (Streamlit)
    # would fill up. savefig and st.pyplot work on it as usual.
    fig = Figure(figsize=(8, 6))
    ax = fig.subplots()

    artists = [
        _HomeValuesArtist(results.home_values),
        _NetFinancialValuesArtist(results.net_investment_values),
        _LoanValuesArtist(results.amortized_loan),
        _TotalValuesArtist(results.total_values),
    ]

    if results.first_shortfall_month is not None:
        # Monthly time points are in years: month m is at m / 12.
        ax.axvline(
            results.first_shortfall_month / 12,
            color="grey",
            linestyle="--",
            label="First shortfall",
        )

    _plot_and_format(ax, artists)
    fig.tight_layout()

    return fig
