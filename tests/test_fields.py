import pytest
from pydantic import ValidationError
from pydantic_core import ErrorDetails

from dk_home_financing import fields
from dk_home_financing.config import Config


def test_every_config_field_is_in_exactly_one_group() -> None:
    grouped = [
        name for names in fields.FIELD_GROUPS.values() for name in names
    ]
    assert sorted(grouped) == sorted(Config.model_fields)


def _only_error(**fields_: object) -> ErrorDetails:
    with pytest.raises(ValidationError) as excinfo:
        Config.model_validate(fields_)
    (error,) = excinfo.value.errors(include_url=False)
    return error


def test_format_percent_drops_float_noise() -> None:
    assert fields.format_percent(0.07) == "7%"


def test_error_message_states_rate_limits_in_percent() -> None:
    error = _only_error(home_appreciation_rate=-1.5)
    assert fields.error_message(error) == "Input should be greater than -100%"


def test_error_message_keeps_other_limits() -> None:
    error = _only_error(home_price=0)
    assert fields.error_message(error) == "Input should be greater than 0"


def test_error_message_drops_the_value_error_prefix() -> None:
    error = _only_error(n_years=5, interest_only_years=5)
    assert fields.error_message(error) == (
        "the interest-only period must be shorter than the years simulated"
    )
