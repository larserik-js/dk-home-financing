"""Command-line interface: `homefin`.

Every `Config` field is an option. `--help` shows each field's description
and default: rates in percent (7%), whole amounts without decimals
(10000000).
"""

import argparse
import sys
from pathlib import Path

from pydantic import ValidationError
from pydantic_core import ErrorDetails

from . import plotting, scenario
from .config import Config as Cfg
from .fields import (
    FIELD_GROUPS,
    error_message,
    field_choices,
    field_type,
    format_percent,
    is_fraction,
)
from .output import OutputManager


# Option names per Config field: shorter than the field names, with a
# one-letter flag for the most used parameters.
_OPTION_NAMES: dict[str, tuple[str, ...]] = {
    "home_price": ("-p", "--price"),
    "init_cash": ("--cash",),
    "init_net_monthly_income": ("--income",),
    "init_monthly_living_expenses": ("--expenses",),
    "wage_growth_rate": ("--wage-growth",),
    "inflation_rate": ("--inflation",),
    "loan_amount": ("-l", "--loan"),
    "n_years": ("--years",),
    "interest_only_years": ("--interest-only",),
    "loan_interest_rate": ("--loan-rate",),
    "home_appreciation_rate": ("-a", "--appreciation"),
    "equity_tax_cutoff_growth_rate": ("--equity-cutoff-growth",),
    "national_home_price_growth_rate": ("--national-price-growth",),
    "financial_return_rate": ("--return",),
    "n_adults": ("--adults",),
}


def _format_default(field_name: str) -> str:
    value = Cfg.model_fields[field_name].default
    if is_fraction(field_name):
        return format_percent(value)
    # Whole-number floats such as 1e7 print as 10000000, as typed.
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def _option_label(field_name: str) -> str:
    """The option as argparse names it in errors, e.g. -p/--price."""
    return "/".join(_OPTION_NAMES[field_name])


def _format_error(error: ErrorDetails) -> str:
    message = error_message(error)
    if not error["loc"]:
        return message
    return f"argument {_option_label(str(error['loc'][0]))}: {message}"


def _add_field_option(group: argparse._ArgumentGroup, name: str) -> None:
    field = Cfg.model_fields[name]
    help_text = f"{field.description or ''} (default: {_format_default(name)})"
    names = _OPTION_NAMES[name]
    choices = field_choices(name)
    metavar: str | None
    if choices:
        # Show the choices ({1,2}) instead of a name in the usage.
        metavar = None
    elif is_fraction(name):
        metavar = "PCT"
    else:
        metavar = names[-1][2:].replace("-", "_").upper()
    group.add_argument(
        *names,
        dest=name,
        metavar=metavar,
        type=field_type(name),
        choices=choices,
        # Leave out options not given, so Config supplies the defaults.
        default=argparse.SUPPRESS,
        # argparse %-formats help strings; escape the literal %.
        help=help_text.replace("%", "%%"),
    )


def params_from_cli(argv: list[str] | None = None) -> tuple[Cfg, Path]:
    """Return the scenario and the folder to save the plot in."""
    parser = argparse.ArgumentParser(prog="homefin")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("."),
        metavar="DIR",
        help="Folder to save home_financing.pdf in, created if missing"
        " (default: the current folder)",
    )

    for title, field_names in FIELD_GROUPS.items():
        group = parser.add_argument_group(title)
        for name in field_names:
            _add_field_option(group, name)

    args = vars(parser.parse_args(argv))
    output_dir = args.pop("output")
    fields = {
        name: value / 100 if is_fraction(name) else value
        for name, value in args.items()
    }
    try:
        cfg = Cfg(**fields)
    except ValidationError as e:
        errors = e.errors(include_url=False)
        parser.error("; ".join(_format_error(error) for error in errors))
    return cfg, output_dir


def _print_info(cfg: Cfg, results: scenario.Results) -> None:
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
    """Run one scenario: print its key figures and save its plot.

    If the monthly funds go negative, the key figures end with a warning
    that names the first such month and its year, both counted from 1
    (month 13 is in year 2). The plot is still saved.

    If the cash does not cover the down payment and fees, print only a
    "Not affordable" message with that reason to stderr, and save no plot.

    `argv` defaults to the command line. Return the exit code: 1 if the
    home is not affordable, else 0. Invalid options exit with code 2.
    """
    cfg, output_dir = params_from_cli(argv)

    results = scenario.calc_results(cfg)
    if results is None:
        print(
            "Not affordable: the cash does not cover the down payment and "
            "fees.",
            file=sys.stderr,
        )
        return 1

    _print_info(cfg, results)

    fig = plotting.plot(results)

    output = OutputManager(base_dir=str(output_dir))
    output_path = output.file_path("home_financing.pdf")
    fig.savefig(output_path)
    print(f"Saved plot to {output_path}.")
    return 0
