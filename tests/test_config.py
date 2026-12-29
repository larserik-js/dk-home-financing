from typing import Any

import pytest
from pydantic import ValidationError

from dk_home_financing.config import (
    FRACTION,
    MAX_LOAN_TO_VALUE_RATIO,
    Config,
    exceeds_loan_limit,
)

# Rate fields: every Config field whose name ends in "_rate" (the
# architecture's "rate fields", marked with FRACTION).
RATE_FIELDS = [name for name in Config.model_fields if name.endswith("_rate")]

# Rates that must stay above -100 % (gt=-1); the loan rate has its own
# floor of 0 (ge=0).
GROWTH_RATE_FIELDS = [
    name for name in RATE_FIELDS if name != "loan_interest_rate"
]

# Amounts that may be zero but not negative (ge=0).
NON_NEGATIVE_AMOUNTS = [
    "init_cash",
    "init_net_monthly_income",
    "init_monthly_living_expenses",
    "loan_amount",
]


def _rejected_fields(invalid: dict[str, Any]) -> set[object]:
    # The fields named in the ValidationError's locations.
    with pytest.raises(ValidationError) as exc_info:
        Config.model_validate(invalid)
    return {loc for error in exc_info.value.errors() for loc in error["loc"]}


# --- Defaults and descriptions ----------------------------------------------


def test_every_config_field_has_a_default_and_help_text() -> None:
    for name, field in Config.model_fields.items():
        assert field.default is not None, name
        assert field.description, name


def test_default_config_is_valid() -> None:
    # Config docstring: "The inputs of one scenario, with their defaults";
    # the defaults on their own make a valid scenario.
    Config()


def test_rate_descriptions_state_effective_or_nominal_convention() -> None:
    # ADR 0001: every rate is effective annual except loan_interest_rate,
    # which is nominal; each description states its convention.
    for name in RATE_FIELDS:
        description = Config.model_fields[name].description or ""
        expected = (
            "nominal annual"
            if name == "loan_interest_rate"
            else "effective annual"
        )
        assert expected in description, name


def test_every_rate_field_is_marked_as_a_fraction() -> None:
    # Architecture, Inputs: "Rate fields carry json_schema_extra=FRACTION";
    # no other field carries it.
    for name, field in Config.model_fields.items():
        is_rate = name in RATE_FIELDS
        assert (field.json_schema_extra == FRACTION) == is_rate, name


# --- Limits of single fields ------------------------------------------------


def test_home_price_must_be_positive() -> None:
    # gt=0: zero is rejected, any positive price is accepted. The loan is
    # set to 0 so that it stays within the price.
    assert _rejected_fields({"home_price": 0.0}) == {"home_price"}
    cfg = Config(home_price=1.0, loan_amount=0.0)
    assert cfg.home_price == pytest.approx(1.0)


@pytest.mark.parametrize("name", NON_NEGATIVE_AMOUNTS)
def test_amounts_may_be_zero(name: str) -> None:
    cfg = Config.model_validate({name: 0.0})
    assert getattr(cfg, name) == pytest.approx(0.0)


@pytest.mark.parametrize("name", NON_NEGATIVE_AMOUNTS)
def test_amounts_may_not_be_negative(name: str) -> None:
    assert _rejected_fields({name: -0.01}) == {name}


def test_one_simulated_year_is_the_minimum() -> None:
    # ge=1; with one year, the interest-only period must be 0.
    assert Config(n_years=1, interest_only_years=0).n_years == 1
    assert _rejected_fields({"n_years": 0}) == {"n_years"}


def test_interest_only_years_may_be_zero_but_not_negative() -> None:
    assert Config(interest_only_years=0).interest_only_years == 0
    assert _rejected_fields({"interest_only_years": -1}) == {
        "interest_only_years"
    }


def test_loan_interest_rate_may_be_zero_but_not_negative() -> None:
    # ge=0. A 0 % rate passes validation, although annuity_payment does
    # not handle it yet (recorded todo: fix the code or make this gt=0).
    cfg = Config(loan_interest_rate=0.0)
    assert cfg.loan_interest_rate == pytest.approx(0.0)
    assert _rejected_fields({"loan_interest_rate": -0.0001}) == {
        "loan_interest_rate"
    }


@pytest.mark.parametrize("name", GROWTH_RATE_FIELDS)
def test_growth_rates_may_be_negative_above_minus_100_percent(
    name: str,
) -> None:
    # gt=-1: -99 % is accepted, -100 % is rejected.
    cfg = Config.model_validate({name: -0.99})
    assert getattr(cfg, name) == pytest.approx(-0.99)
    assert _rejected_fields({name: -1.0}) == {name}


@pytest.mark.parametrize("n_adults", [1, 2])
def test_one_or_two_adults_are_accepted(n_adults: int) -> None:
    assert Config.model_validate({"n_adults": n_adults}).n_adults == n_adults


@pytest.mark.parametrize("n_adults", [0, 3])
def test_other_numbers_of_adults_are_rejected(n_adults: int) -> None:
    assert _rejected_fields({"n_adults": n_adults}) == {"n_adults"}


# --- Limits across fields ---------------------------------------------------


def test_interest_only_period_one_year_shorter_than_simulation_is_valid() -> (
    None
):
    cfg = Config(n_years=10, interest_only_years=9)
    assert cfg.interest_only_years == 9


@pytest.mark.parametrize("interest_only_years", [10, 11])
def test_interest_only_period_not_shorter_than_simulation_is_rejected(
    interest_only_years: int,
) -> None:
    with pytest.raises(
        ValidationError, match="interest-only period must be shorter"
    ):
        Config(n_years=10, interest_only_years=interest_only_years)


def test_realkredit_limit_is_80_percent_of_the_price() -> None:
    # Config docstring: "80 % of the home price, the realkredit limit".
    assert MAX_LOAN_TO_VALUE_RATIO == pytest.approx(0.8)


# 80 % of 10M is 8M.
@pytest.mark.parametrize(
    "loan_amount",
    [
        pytest.param(8_000_001.0, id="just above the limit"),
        pytest.param(11e6, id="above the price"),
    ],
)
def test_a_loan_above_80_percent_of_the_price_is_rejected(
    loan_amount: float,
) -> None:
    with pytest.raises(ValidationError, match="80%"):
        Config(home_price=10e6, loan_amount=loan_amount)


@pytest.mark.parametrize(
    ("home_price", "loan_amount"),
    [
        pytest.param(10e6, 8e6, id="exact product"),
        # 0.8 * 5,000,000.85 = 4,000,000.68, but as floats the product
        # is just below the loan.
        pytest.param(5_000_000.85, 4_000_000.68, id="float error"),
    ],
)
def test_a_loan_of_exactly_80_percent_of_the_price_is_accepted(
    home_price: float, loan_amount: float
) -> None:
    assert not exceeds_loan_limit(loan_amount, home_price)
    cfg = Config(home_price=home_price, loan_amount=loan_amount)
    assert cfg.loan_amount == pytest.approx(loan_amount)


# --- Unknown fields ---------------------------------------------------------


def test_unknown_fields_are_rejected() -> None:
    assert _rejected_fields({"home_prise": 1e7}) == {"home_prise"}
