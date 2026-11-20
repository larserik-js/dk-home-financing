"""Command-line interface: `homefin`."""

import argparse
import sys
from pathlib import Path
from typing import Literal, get_args, get_origin

from pydantic import ValidationError
from pydantic_core import ErrorDetails

from . import home_financing
from .home_financing import Config as Cfg
from .output import OutputManager


def _arg_type(annotation: object) -> type[int] | type[float]:
    # Config fields are floats, ints, or Literals of ints (n_adults);
    # Pydantic checks the parsed values.
    if annotation is int or get_origin(annotation) is Literal:
        return int
    return float


def _arg_choices(annotation: object) -> tuple[object, ...] | None:
    if get_origin(annotation) is Literal:
        return get_args(annotation)
    return None


def _option_name(field_name: str) -> str:
    return f"--{field_name.replace('_', '-')}"


def _format_error(error: ErrorDetails) -> str:
    message = error["msg"].removeprefix("Value error, ")
    if not error["loc"]:
        # A model validator: the message names the fields.
        return message
    return f"argument {_option_name(str(error['loc'][0]))}: {message}"


def _params_from_cli(argv: list[str] | None = None) -> tuple[Cfg, Path]:
    """Return the scenario and the folder to save the plot in."""
    parser = argparse.ArgumentParser(prog="homefin")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("."),
        metavar="DIR",
        help="Folder to save home_financing.pdf in (created if missing;"
        " default: the current folder)",
    )

    for name, field in Cfg.model_fields.items():
        # argparse %-formats help strings; escape the literal %.
        description = field.description or ""
        # argparse maps --init-cash back to the field name init_cash.
        parser.add_argument(
            _option_name(name),
            type=_arg_type(field.annotation),
            choices=_arg_choices(field.annotation),
            default=field.default,
            help=description.replace("%", "%%"),
        )

    args = vars(parser.parse_args(argv))
    output_dir = args.pop("output")
    try:
        cfg = Cfg(**args)
    except ValidationError as e:
        errors = e.errors(include_url=False)
        parser.error("; ".join(_format_error(error) for error in errors))
    return cfg, output_dir


def _print_info(cfg: Cfg, results: home_financing.Results) -> None:
    loan = results.realkredit_loan
    print(f"- Initial cash = {cfg.init_cash:.2f} DKK.")
    print(f"- Home price = {cfg.home_price:.2f} DKK.")
    print(
        f"- Take a loan of {loan.init_principal:.2f} DKK, "
        + f"corresponding to {loan.loan_to_value_ratio * 100.0:.0f}% "
        + "of the price, kurstab and kursskæring included."
    )
    print(f"- Pay {loan.fees:.2f} DKK in loan fees.")
    print(
        "- Buy the home with the borrowed money, "
        + f"and {loan.down_payment:.2f} DKK "
        + "as down payment."
    )
    print(
        f"- Invest {results.init_investment:.2f} DKK "
        + "(available cash after loan plus residual income)."
    )
    print(
        f"- Each month, pay {results.first_monthly_payment:.2f} DKK "
        + "in loan payments "
        "(increases after interest-only period)!"
    )
    print("- Each month, invest the residual household income.")
    print(
        f"- Final net worth after {cfg.n_years} years: "
        + f"{results.final_net_worth:.2f} DKK."
    )
    if results.first_shortfall_month is not None:
        print(
            "- Warning: the monthly funds go negative from month "
            f"{results.first_shortfall_month} (year "
            f"{(results.first_shortfall_month - 1) // 12 + 1}); later "
            "values are rough."
        )


def main(argv: list[str] | None = None) -> int:
    cfg, output_dir = _params_from_cli(argv)

    results = home_financing.calc_results(cfg)
    if results is None:
        print(
            "Not affordable: the cash does not cover the down payment and "
            "fees.",
            file=sys.stderr,
        )
        return 1

    _print_info(cfg, results)

    fig = home_financing.plot(results)

    output = OutputManager(base_dir=str(output_dir))
    output_path = output.file_path("home_financing.pdf")
    fig.savefig(output_path)
    print(f"Saved plot to {output_path}.")
    return 0
