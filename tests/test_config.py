import pytest
from pydantic import ValidationError

from dk_home_financing.config import Config


def test_every_config_field_has_a_default_and_help_text() -> None:
    for name, field in Config.model_fields.items():
        assert field.default is not None, name
        assert field.description, name


@pytest.mark.parametrize(
    "invalid",
    [
        {"home_price": 0.0},
        {"init_cash": -1.0},
        {"loan_amount": -1.0},
        {"n_years": 0},
        {"interest_only_years": -1},
        {"loan_interest_rate": -0.01},
        {"inflation_rate": -1.0},
    ],
)
def test_config_rejects_out_of_range_values(invalid: dict[str, float]) -> None:
    with pytest.raises(ValidationError, match=next(iter(invalid))):
        Config.model_validate(invalid)


def test_config_rejects_interest_only_years_not_below_duration() -> None:
    with pytest.raises(
        ValidationError, match="interest-only period must be shorter"
    ):
        Config(n_years=10, interest_only_years=10)


def test_config_rejects_unknown_fields() -> None:
    with pytest.raises(ValidationError, match="home_prise"):
        Config.model_validate({"home_prise": 1e7})


@pytest.mark.parametrize("n_adults", [0, 3])
def test_config_rejects_other_than_one_or_two_adults(n_adults: int) -> None:
    with pytest.raises(ValueError, match="n_adults"):
        Config(n_adults=n_adults)
