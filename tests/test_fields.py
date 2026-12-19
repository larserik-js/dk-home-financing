from typing import Any, Literal, get_args, get_origin

import pytest
from pydantic import ValidationError
from pydantic_core import ErrorDetails

from dk_home_financing import fields
from dk_home_financing.config import Config

# Rate fields: every Config field whose name ends in "_rate" (the
# architecture's "rate fields", marked with FRACTION; see test_config).
RATE_FIELDS = [name for name in Config.model_fields if name.endswith("_rate")]


def _only_error(**fields_: Any) -> ErrorDetails:
    # The single error that Config raises for the given inputs.
    with pytest.raises(ValidationError) as excinfo:
        Config.model_validate(fields_)
    (error,) = excinfo.value.errors(include_url=False)
    return error


# --- FIELD_GROUPS -----------------------------------------------------------


def test_every_config_field_is_in_exactly_one_group() -> None:
    # PRD app.md: one input per Config field, grouped as in the CLI.
    grouped = [
        name for names in fields.FIELD_GROUPS.values() for name in names
    ]
    assert sorted(grouped) == sorted(Config.model_fields)


# --- is_fraction ------------------------------------------------------------


def test_rate_fields_are_entered_in_percent() -> None:
    for name in RATE_FIELDS:
        assert fields.is_fraction(name), name


def test_fields_that_are_not_rates_are_not_entered_in_percent() -> None:
    for name in Config.model_fields:
        if name not in RATE_FIELDS:
            assert not fields.is_fraction(name), name


# --- field_type -------------------------------------------------------------


def test_float_fields_are_parsed_as_floats() -> None:
    # home_price: float; loan_interest_rate: float.
    assert fields.field_type("home_price") is float
    assert fields.field_type("loan_interest_rate") is float


def test_int_fields_are_parsed_as_ints() -> None:
    # n_years: int; interest_only_years: int.
    assert fields.field_type("n_years") is int
    assert fields.field_type("interest_only_years") is int


def test_literal_field_is_parsed_as_the_type_of_its_choices() -> None:
    # n_adults: Literal[1, 2], so its input is parsed as an int.
    assert fields.field_type("n_adults") is int


def test_every_field_is_parsed_as_its_annotated_type() -> None:
    # The annotation, or for a Literal the type of its values.
    for name, field in Config.model_fields.items():
        choices = get_args(field.annotation)
        expected = type(choices[0]) if choices else field.annotation
        assert fields.field_type(name) is expected, name


# --- field_choices ----------------------------------------------------------


def test_literal_field_has_its_allowed_values_as_choices() -> None:
    # Config: n_adults is "1 or 2".
    assert fields.field_choices("n_adults") == (1, 2)


def test_fields_that_are_not_literals_have_no_choices() -> None:
    for name, field in Config.model_fields.items():
        if get_origin(field.annotation) is not Literal:
            assert fields.field_choices(name) is None, name


# --- format_percent ---------------------------------------------------------


def test_format_percent_drops_float_noise() -> None:
    # Docstring example: 0.07 -> 7% (0.07 * 100 is 7.000000000000001).
    assert fields.format_percent(0.07) == "7%"


def test_format_percent_keeps_decimals_of_the_percentage() -> None:
    # 0.045 * 100 = 4.5.
    assert fields.format_percent(0.045) == "4.5%"


def test_format_percent_of_zero_is_zero_percent() -> None:
    assert fields.format_percent(0.0) == "0%"


def test_format_percent_of_a_negative_fraction_is_negative() -> None:
    # -1 * 100 = -100, the floor of the growth rates.
    assert fields.format_percent(-1.0) == "-100%"


# --- error_message ----------------------------------------------------------


def test_error_message_states_a_rate_floor_in_percent() -> None:
    # Growth rates have gt=-1, i.e. -100 %.
    error = _only_error(home_appreciation_rate=-1.5)
    assert fields.error_message(error) == "Input should be greater than -100%"


def test_error_message_states_an_inclusive_rate_floor_in_percent() -> None:
    # loan_interest_rate has ge=0, i.e. 0 %.
    error = _only_error(loan_interest_rate=-0.01)
    assert fields.error_message(error) == (
        "Input should be greater than or equal to 0%"
    )


def test_error_message_states_a_rate_ceiling_in_percent() -> None:
    # No Config field has an upper limit, so the error is built by hand in
    # the shape Pydantic gives an lt=0.5 violation; 0.5 is 50 %.
    error: ErrorDetails = {
        "type": "less_than",
        "loc": ("loan_interest_rate",),
        "msg": "Input should be less than 0.5",
        "input": 0.6,
        "ctx": {"lt": 0.5},
    }
    assert fields.error_message(error) == "Input should be less than 50%"


def test_error_message_states_an_inclusive_rate_ceiling_in_percent() -> None:
    # Built by hand as above, for an le=0.25 violation; 0.25 is 25 %.
    error: ErrorDetails = {
        "type": "less_than_equal",
        "loc": ("loan_interest_rate",),
        "msg": "Input should be less than or equal to 0.25",
        "input": 0.3,
        "ctx": {"le": 0.25},
    }
    assert fields.error_message(error) == (
        "Input should be less than or equal to 25%"
    )


def test_error_message_keeps_limits_of_other_fields() -> None:
    # home_price has gt=0 and is an amount, not a rate.
    error = _only_error(home_price=0)
    assert fields.error_message(error) == "Input should be greater than 0"


def test_error_message_keeps_errors_of_rate_fields_that_are_not_limits() -> (
    None
):
    # Only limits are restated; a value that is not a number is not one.
    error = _only_error(inflation_rate="not a number")
    assert fields.error_message(error) == error["msg"]


def test_error_message_keeps_errors_of_choices() -> None:
    error = _only_error(n_adults=3)
    assert fields.error_message(error) == error["msg"]


def test_error_message_of_a_model_validator_names_the_fields() -> None:
    # Docstring: Pydantic's "Value error, " prefix is dropped.
    error = _only_error(n_years=5, interest_only_years=5)
    assert fields.error_message(error) == (
        "the interest-only period must be shorter than the years simulated"
    )


def test_error_message_keeps_the_error_of_an_unknown_field() -> None:
    error = _only_error(unknown_field=1)
    assert fields.error_message(error) == error["msg"]
