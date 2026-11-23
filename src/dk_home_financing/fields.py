"""How user interfaces present the `Config` fields, UI-free.

Shared by the CLI and the Streamlit app.
"""

from typing import Literal, get_args, get_origin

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
    """The type to parse the field's input as."""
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
