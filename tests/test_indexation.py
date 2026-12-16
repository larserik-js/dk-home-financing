import numpy as np
import pytest

from dk_home_financing.indexation import index_amounts

BASE_AMOUNT = 1000.0
GROWTH_RATE = 0.03
N_YEARS = 5


# index_amounts


def test_returns_one_amount_per_year() -> None:
    amounts = index_amounts(BASE_AMOUNT, GROWTH_RATE, N_YEARS)
    assert amounts.shape == (N_YEARS,)


def test_zero_years_give_no_amounts() -> None:
    # Docstring: "years 0 to n_years - 1", an empty range for n_years = 0.
    amounts = index_amounts(BASE_AMOUNT, GROWTH_RATE, 0)
    assert amounts.shape == (0,)


def test_first_year_is_the_base_amount() -> None:
    amounts = index_amounts(BASE_AMOUNT, GROWTH_RATE, N_YEARS)
    assert amounts[0] == pytest.approx(BASE_AMOUNT)


def test_each_year_grows_by_the_effective_annual_rate() -> None:
    # 1000 * 1.03 ** k for k = 0..4. An effective annual rate gives 1030
    # after one year, not the continuous 1000 * exp(0.03) = 1030.45.
    amounts = index_amounts(BASE_AMOUNT, GROWTH_RATE, N_YEARS)
    expected = [1000.0, 1030.0, 1060.9, 1092.727, 1125.50881]
    np.testing.assert_allclose(amounts, expected)


def test_zero_growth_keeps_the_amount_fixed() -> None:
    amounts = index_amounts(BASE_AMOUNT, 0.0, N_YEARS)
    np.testing.assert_allclose(amounts, BASE_AMOUNT)


def test_negative_growth_shrinks_the_amount_each_year() -> None:
    # 1000 * 0.9 ** k for k = 0..4.
    amounts = index_amounts(BASE_AMOUNT, -0.10, N_YEARS)
    np.testing.assert_allclose(amounts, [1000.0, 900.0, 810.0, 729.0, 656.1])


def test_negative_years_raise_value_error() -> None:
    # Docstring: "n_years must be at least 0".
    with pytest.raises(ValueError):
        index_amounts(BASE_AMOUNT, GROWTH_RATE, -1)


def test_growth_rate_of_minus_one_raises_value_error() -> None:
    # Docstring: "growth_rate above -1 (-100 %)", so -1 itself is rejected.
    with pytest.raises(ValueError):
        index_amounts(BASE_AMOUNT, -1.0, N_YEARS)


def test_growth_rate_below_minus_one_raises_value_error() -> None:
    with pytest.raises(ValueError):
        index_amounts(BASE_AMOUNT, -1.5, N_YEARS)


def test_growth_rate_just_above_minus_one_is_accepted() -> None:
    # Lower edge of "growth_rate above -1": 1000 * 0.01 ** k for k = 0..4.
    amounts = index_amounts(BASE_AMOUNT, -0.99, N_YEARS)
    np.testing.assert_allclose(amounts, [1000.0, 10.0, 0.1, 0.001, 0.00001])
