"""How user interfaces present the `Config` fields, UI-free.

Shared by the CLI and the Streamlit app.
"""

from typing import Literal, get_args, get_origin

from pydantic_core import ErrorDetails

from . import config
from .config import Config

# Config fields per section, in display order. n_years sits under Loan
# while the loan runs for the whole simulation.
FIELD_GROUPS: dict[str, tuple[str, ...]] = {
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


def is_fraction(field_name: str) -> bool:
    """Whether the field is a rate, entered in percent."""
    extra = Config.model_fields[field_name].json_schema_extra
    return extra == config.FRACTION


def field_type(field_name: str) -> type[int] | type[float]:
    """The type to parse the field's input as.

    The field's annotation, or for a Literal the type of its choices.
    """
    # Config fields are floats, ints, or Literals of ints (n_adults);
    # Pydantic checks the parsed values.
    annotation = Config.model_fields[field_name].annotation
    if annotation is int or get_origin(annotation) is Literal:
        return int
    return float


def field_choices(field_name: str) -> tuple[object, ...] | None:
    """The allowed values of a Literal field, else None."""
    annotation = Config.model_fields[field_name].annotation
    if get_origin(annotation) is Literal:
        return get_args(annotation)
    return None


# Pydantic's limit constraints, as worded in its error messages.
_LIMIT_WORDS = {
    "gt": "greater than",
    "ge": "greater than or equal to",
    "lt": "less than",
    "le": "less than or equal to",
}


def format_percent(fraction: float) -> str:
    """A fraction in percent, e.g. 0.07 -> 7%."""
    # :g drops float noise such as 7.000000000000001 from 0.07 * 100. No
    # space before %, so a line break cannot split it from the number.
    return f"{fraction * 100:g}%"


def error_message(error: ErrorDetails) -> str:
    """A validation error's message, with rate limits in percent.

    Pydantic's "Value error, " prefix is dropped. A limit error of a rate
    field (gt, ge, lt or le) reads "Input should be <limit words> <limit
    in percent>", e.g. "Input should be greater than 0%".

    The interface adds which input it concerns: errors from a model
    validator have no location, as their message names the fields.
    """
    message = error["msg"].removeprefix("Value error, ")
    if not error["loc"]:
        return message
    name = str(error["loc"][0])
    ctx = error.get("ctx", {})
    if name in Config.model_fields and is_fraction(name):
        # Pydantic states the limit as a fraction; show it in percent.
        for key, words in _LIMIT_WORDS.items():
            if key in ctx:
                limit = format_percent(ctx[key])
                message = f"Input should be {words} {limit}"
    return message
