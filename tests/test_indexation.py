import numpy as np
import pytest

from dk_home_financing.indexation import index_amounts

BASE_AMOUNT = 1000.0
GROWTH_RATE = 0.03
N_YEARS = 5


def test_returns_one_amount_per_year() -> None:
    amounts = index_amounts(BASE_AMOUNT, GROWTH_RATE, N_YEARS)
    assert amounts.shape == (N_YEARS,)


def test_first_year_is_the_base_amount() -> None:
    amounts = index_amounts(BASE_AMOUNT, GROWTH_RATE, N_YEARS)
    assert amounts[0] == pytest.approx(BASE_AMOUNT)


def test_amounts_compound_yearly() -> None:
    amounts = index_amounts(BASE_AMOUNT, GROWTH_RATE, N_YEARS)
    assert amounts[2] == pytest.approx(BASE_AMOUNT * 1.03 * 1.03)


def test_zero_growth_keeps_the_amount_fixed() -> None:
    amounts = index_amounts(BASE_AMOUNT, 0.0, N_YEARS)
    np.testing.assert_allclose(amounts, BASE_AMOUNT)


def test_negative_growth_shrinks_the_amount() -> None:
    amounts = index_amounts(BASE_AMOUNT, -0.10, N_YEARS)
    assert amounts[1] == pytest.approx(900.0)
