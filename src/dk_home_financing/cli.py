"""Command-line interface: `homefin`."""

import argparse
import sys
from pathlib import Path
from typing import Literal, get_args, get_origin

from pydantic import ValidationError
from pydantic_core import ErrorDetails

from . import home_financing
from . import config, plotting
from .config import Config as Cfg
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


# Config fields per help section, in the order shown by --help. n_years
# sits under Loan while the loan runs for the whole simulation.
_OPTION_GROUPS: dict[str, tuple[str, ...]] = {
    "Home": ("home_price", "home_appreciation_rate"),
    "Household": (
        "init_cash",
        "init_net_monthly_income",
        "init_monthly_living_expenses",
        "n_adults",
    ),
    "Loan": (
        "loan_amount",
        "loan_interest_rate",
        "interest_only_years",
        "n_years",
    ),
    "Growth assumptions": (
        "financial_return_rate",
        "wage_growth_rate",
        "inflation_rate",
        "national_home_price_growth_rate",
        "equity_tax_cutoff_growth_rate",
    ),
}


# Pydantic's limit constraints, as worded in its error messages.
_LIMIT_WORDS = {
    "gt": "greater than",
    "ge": "greater than or equal to",
    "lt": "less than",
    "le": "less than or equal to",
}


def _is_fraction(field_name: str) -> bool:
    """Whether the field is a rate, entered in percent at the CLI."""
    extra = Cfg.model_fields[field_name].json_schema_extra
    return extra == config.FRACTION


def _format_percent(fraction: float) -> str:
    # :g drops float noise such as 7.000000000000001 from 0.07 * 100. No
    # space before %, so argparse cannot wrap it onto a line of its own.
    return f"{fraction * 100:g}%"


def _format_default(field_name: str) -> str:
    value = Cfg.model_fields[field_name].default
    if _is_fraction(field_name):
        return _format_percent(value)
    # Whole-number floats such as 1e7 print as 10000000, as typed.
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def _option_label(field_name: str) -> str:
    """The option as argparse names it in errors, e.g. -p/--price."""
    return "/".join(_OPTION_NAMES[field_name])


def _format_error(error: ErrorDetails) -> str:
    message = error["msg"].removeprefix("Value error, ")
    if not error["loc"]:
        # A model validator: the message names the fields.
        return message
    name = str(error["loc"][0])
    ctx = error.get("ctx", {})
    if _is_fraction(name):
        # Pydantic states the limit as a fraction; show it in percent.
        for key, words in _LIMIT_WORDS.items():
            if key in ctx:
                limit = _format_percent(ctx[key])
                message = f"Input should be {words} {limit}"
    return f"argument {_option_label(name)}: {message}"


def _add_field_option(group: argparse._ArgumentGroup, name: str) -> None:
    field = Cfg.model_fields[name]
    help_text = f"{field.description or ''} (default: {_format_default(name)})"
    names = _OPTION_NAMES[name]
    choices = _arg_choices(field.annotation)
    metavar: str | None
    if choices:
        # Show the choices ({1,2}) instead of a name in the usage.
        metavar = None
    elif _is_fraction(name):
        metavar = "PCT"
    else:
        metavar = names[-1][2:].replace("-", "_").upper()
    group.add_argument(
        *names,
        dest=name,
        metavar=metavar,
        type=_arg_type(field.annotation),
        choices=choices,
        # Leave out options not given, so Config supplies the defaults.
        default=argparse.SUPPRESS,
        # argparse %-formats help strings; escape the literal %.
        help=help_text.replace("%", "%%"),
    )


def _params_from_cli(argv: list[str] | None = None) -> tuple[Cfg, Path]:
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

    for title, field_names in _OPTION_GROUPS.items():
        group = parser.add_argument_group(title)
        for name in field_names:
            _add_field_option(group, name)

    args = vars(parser.parse_args(argv))
    output_dir = args.pop("output")
    fields = {
        name: value / 100 if _is_fraction(name) else value
        for name, value in args.items()
    }
    try:
        cfg = Cfg(**fields)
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

    fig = plotting.plot(results)

    output = OutputManager(base_dir=str(output_dir))
    output_path = output.file_path("home_financing.pdf")
    fig.savefig(output_path)
    print(f"Saved plot to {output_path}.")
    return 0
