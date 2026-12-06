"""Compare final net worth across loan amounts and home prices.

Runs a grid of scenarios over home prices, loan amounts, loan interest
rates and home appreciation rates (the ranges are set in `_main`), in
parallel processes. Writes the table to `outputs/final_portfolio_vals.csv`
and a plot to `outputs/final_portfolio_vals.pdf`.

Run from the repo root: `uv run python scripts/final_portfolio_vals.py`.
"""

from itertools import product
from concurrent.futures import ProcessPoolExecutor

import matplotlib.pyplot as plt
from matplotlib import ticker
from matplotlib.axes import Axes
from matplotlib.figure import Figure
import numpy as np
import pandas as pd

from dk_home_financing import scenario
from dk_home_financing.config import Config
from dk_home_financing.output import OutputManager
from dk_home_financing.typing_aliases import FloatArray


_TITLE_SIZE = 8
_LEGEND_TITLE_SIZE = 6


def _make_configs(
    home_prices: FloatArray,
    init_cash: float,
    loan_amounts: FloatArray,
    loan_interest_rates: FloatArray,
    home_appreciation_rates: FloatArray,
) -> list[Config]:
    configs = [
        Config(
            home_price=hp,
            init_cash=init_cash,
            loan_amount=loan,
            loan_interest_rate=lr,
            home_appreciation_rate=hr,
        )
        for hp, loan, lr, hr in product(
            home_prices,
            loan_amounts,
            loan_interest_rates,
            home_appreciation_rates,
        )
    ]
    return configs


def _get_final_val(cfg: Config) -> float:
    results = scenario.calc_results(cfg)
    # Shortfalls count as not affordable here, as before.
    if results is not None and results.first_shortfall_month is None:
        final_val = results.total_values.values[-1]
    else:
        final_val = np.nan
    return final_val


def _worker(cfg: Config) -> dict[str, float]:
    final_val = _get_final_val(cfg)
    table_row = {
        "home_price": cfg.home_price,
        "init_cash": cfg.init_cash,
        "loan_amount": cfg.loan_amount,
        "loan_interest_rate": cfg.loan_interest_rate,
        "home_appreciation_rate": cfg.home_appreciation_rate,
        "final_value": final_val,
    }
    return table_row


def _get_df(configs: list[Config]) -> pd.DataFrame:
    with ProcessPoolExecutor() as ex:
        rows = list(ex.map(_worker, configs))
    return pd.DataFrame(rows)


def _plot_by_loan_amounts(
    ax: Axes,
    df: pd.DataFrame,
    target_hr: float = 0.06,
    target_lr: float = 0.04,
) -> None:
    subset = df[
        np.isclose(df["home_appreciation_rate"], target_hr)
        & np.isclose(df["loan_interest_rate"], target_lr)
    ]
    wide = subset.pivot(
        index="loan_amount", columns="home_price", values="final_value"
    )
    if wide.dropna(how="all").empty:
        ax.text(0.5, 0.5, "No valid results", ha="center", va="center")
        ax.set_axis_off()
        return

    wide.plot(ax=ax)
    ax.set_xlabel("Loan amount")
    ax.yaxis.set_major_formatter(
        ticker.FuncFormatter(lambda v, _: f"{v / 1e6:.0f}")
    )
    ax.set_ylabel("Final value (millions)")
    ax.set_title(
        f"Home appreciation rate = {target_hr}, "
        f"loan interest rate = {target_lr}",
        size=_TITLE_SIZE,
    )

    handles, labels = ax.get_legend_handles_labels()

    formatted_labels = [f"{float(lbl):.2f}" for lbl in labels]

    ax.legend(
        handles,
        formatted_labels,
        title="Home price",
        title_fontsize=_LEGEND_TITLE_SIZE,
        fontsize=6,
        loc="best",
    )


def _plot_by_home_prices(
    ax: Axes,
    df: pd.DataFrame,
    target_l: float = 5e6,
    target_lr: float = 0.04,
) -> None:
    subset = df[
        np.isclose(df["loan_amount"], target_l)
        & np.isclose(df["loan_interest_rate"], target_lr)
    ]

    wide = subset.pivot(
        index="home_price",
        columns="home_appreciation_rate",
        values="final_value",
    )
    if wide.dropna(how="all").empty:
        ax.text(0.5, 0.5, "No valid results", ha="center", va="center")
        ax.set_axis_off()
        return

    wide.plot(ax=ax)

    ax.set_xlabel("Home price")
    ax.yaxis.set_major_formatter(
        ticker.FuncFormatter(lambda v, _: f"{v / 1e6:.0f}")
    )
    ax.set_title(
        f"Loan amount = {target_l}, interest rate = {target_lr}",
        size=_TITLE_SIZE,
    )

    handles, labels = ax.get_legend_handles_labels()

    formatted_labels = [f"{float(lbl):.3f}" for lbl in labels]

    ax.legend(
        handles,
        formatted_labels,
        title="Home appreciation rate",
        title_fontsize=_LEGEND_TITLE_SIZE,
        fontsize=6,
        loc="lower left",
    )


def _plot(df: pd.DataFrame) -> Figure:
    fig, axs = plt.subplots(1, 2, figsize=(8, 4))

    _plot_by_loan_amounts(axs[0], df)
    _plot_by_home_prices(axs[1], df)

    fig.tight_layout()

    return fig


def _main() -> None:
    output = OutputManager(base_dir="outputs")

    home_prices = np.arange(5e6, 13e6, 1e6, dtype=float)
    init_cash = 6.7e6
    loan_amounts = np.arange(1.5e6, 6.0e6, 5e4, dtype=float)
    loan_interest_rates = np.arange(0.02, 0.07, 0.01, dtype=float)
    home_appreciation_rates = np.arange(0.05, 0.08, 0.005, dtype=float)

    configs = _make_configs(
        home_prices,
        init_cash,
        loan_amounts,
        loan_interest_rates,
        home_appreciation_rates,
    )

    df = _get_df(configs)

    df.to_csv(output.file_path("final_portfolio_vals.csv"))

    fig = _plot(df)

    output_path = output.file_path("final_portfolio_vals.pdf")
    fig.savefig(output_path)


if __name__ == "__main__":
    _main()
