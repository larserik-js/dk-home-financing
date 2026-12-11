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
