import numpy as np
import pytest

from dk_home_financing import tax

CUTOFF = 100.0
LOW_RATE = 0.2
HIGH_RATE = 0.5


def _bracket_taxes(taxable_values: np.ndarray) -> np.ndarray:
    return tax.calc_bracket_taxes(
        cutoff=CUTOFF,
        low_rate=LOW_RATE,
        high_rate=HIGH_RATE,
        taxable_values=taxable_values,
    )


def test_values_below_cutoff_are_taxed_at_low_rate() -> None:
    taxes = _bracket_taxes(np.array([50.0]))
    assert taxes[0] == pytest.approx(LOW_RATE * 50.0)


def test_value_at_cutoff_is_taxed_entirely_at_low_rate() -> None:
    taxes = _bracket_taxes(np.array([CUTOFF]))
    assert taxes[0] == pytest.approx(LOW_RATE * CUTOFF)


def test_only_the_part_above_cutoff_is_taxed_at_high_rate() -> None:
    taxes = _bracket_taxes(np.array([150.0]))
    assert taxes[0] == pytest.approx(LOW_RATE * CUTOFF + HIGH_RATE * 50.0)


def test_zero_value_gives_zero_tax() -> None:
    taxes = _bracket_taxes(np.array([0.0]))
    assert taxes[0] == pytest.approx(0.0)


def test_taxes_are_calculated_per_element() -> None:
    taxes = _bracket_taxes(np.array([0.0, 50.0, CUTOFF, 150.0]))
    expected = np.array(
        [0.0, 10.0, LOW_RATE * CUTOFF, LOW_RATE * CUTOFF + HIGH_RATE * 50.0]
    )
    np.testing.assert_allclose(taxes, expected)


def test_tax_is_continuous_at_cutoff() -> None:
    just_below, just_above = _bracket_taxes(
        np.array([CUTOFF - 1e-9, CUTOFF + 1e-9])
    )
    assert just_above == pytest.approx(just_below)


def test_equity_tax_with_real_rates() -> None:
    # 100_000 DKK of gains: the first EQUITY_TAX_CUTOFF at the low rate,
    # the rest at the high rate.
    taxes = tax.calc_bracket_taxes(
        cutoff=tax.EQUITY_TAX_CUTOFF,
        low_rate=tax.EQUITY_TAX_RATE_LOW,
        high_rate=tax.EQUITY_TAX_RATE_HIGH,
        taxable_values=np.array([100_000.0]),
    )
    expected = 0.27 * 79_400 + 0.42 * (100_000 - 79_400)
    assert taxes[0] == pytest.approx(expected)


def test_capital_tax_rate_combines_bundskat_and_kommuneskat() -> None:
    assert tax.CAPITAL_TAX_RATE == pytest.approx(0.1201 + 0.2339)
