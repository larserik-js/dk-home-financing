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


# calc_bracket_taxes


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


def test_negative_value_gives_negative_tax_at_low_rate() -> None:
    # Docstring: "A negative value gives a negative tax at `low_rate`",
    # even when its size exceeds the cutoff: 0.2 * -150 = -30.
    taxes = _bracket_taxes(np.array([-150.0]))
    assert taxes[0] == pytest.approx(LOW_RATE * -150.0)


def test_taxes_are_calculated_per_element() -> None:
    taxes = _bracket_taxes(np.array([0.0, 50.0, CUTOFF, 150.0]))
    expected = np.array(
        [0.0, 10.0, LOW_RATE * CUTOFF, LOW_RATE * CUTOFF + HIGH_RATE * 50.0]
    )
    np.testing.assert_allclose(taxes, expected)


def test_empty_values_give_empty_taxes() -> None:
    taxes = _bracket_taxes(np.array([], dtype=np.float64))
    assert taxes.shape == (0,)


def test_each_value_is_taxed_with_its_own_cutoff() -> None:
    # The same value 150 against cutoffs 100, 150 and 200:
    # 0.2*100 + 0.5*50 = 45; 0.2*150 = 30; 0.2*150 = 30.
    taxes = tax.calc_bracket_taxes(
        cutoff=np.array([100.0, 150.0, 200.0]),
        low_rate=LOW_RATE,
        high_rate=HIGH_RATE,
        taxable_values=np.array([150.0, 150.0, 150.0]),
    )
    np.testing.assert_allclose(taxes, [45.0, 30.0, 30.0])


def test_tax_is_continuous_at_cutoff() -> None:
    just_below, just_above = _bracket_taxes(
        np.array([CUTOFF - 1e-9, CUTOFF + 1e-9])
    )
    assert just_above == pytest.approx(just_below)


# Interest deduction figures (PSL § 11, cited in the module)


def test_interest_deduction_cutoff_is_50_000_per_person() -> None:
    # PSL § 11: the 8-point reduction applies to the first 50,000 DKK of
    # negative net capital income per person; the amount is not indexed.
    assert tax.INTEREST_DEDUCTION_CUTOFF == pytest.approx(50_000)


def test_interest_deduction_is_8_points_higher_below_cutoff() -> None:
    # Below the cutoff: kommuneskat + 8 points; above: kommuneskat only.
    difference = (
        tax.INTEREST_DEDUCTION_RATE_BELOW_CUTOFF
        - tax.INTEREST_DEDUCTION_RATE_ABOVE_CUTOFF
    )
    assert difference == pytest.approx(0.08)


# Other 2026 figures (sources cited in the module)


def test_interest_deduction_above_cutoff_is_copenhagen_kommuneskat() -> None:
    # Danmarks Statistik, table PSKAT: 23.39 % in Copenhagen.
    assert tax.INTEREST_DEDUCTION_RATE_ABOVE_CUTOFF == pytest.approx(0.2339)


def test_capital_tax_rate_is_bundskat_plus_kommuneskat() -> None:
    # Skatteministeriet, personskatteloven rates: bundskat 12.01 %.
    # Danmarks Statistik, table PSKAT: kommuneskat 23.39 % in Copenhagen.
    assert tax.CAPITAL_TAX_RATE == pytest.approx(0.1201 + 0.2339)


def test_equity_tax_rates_are_27_and_42_percent() -> None:
    # Skatteministeriet, personskatteloven rates: PSL § 8 a, stk. 1 and 2.
    assert tax.EQUITY_TAX_RATE_LOW == pytest.approx(0.27)
    assert tax.EQUITY_TAX_RATE_HIGH == pytest.approx(0.42)


def test_equity_tax_cutoff_is_79_400_per_person() -> None:
    # Skatteministeriet, personskatteloven rates: PSL § 8 a.
    assert tax.EQUITY_TAX_CUTOFF == pytest.approx(79_400)


def test_grundskyld_is_5_1_promille() -> None:
    # Danmarks Statistik, table PSKAT: grundskyldspromille in Copenhagen.
    assert tax.GRUNDSKYLD == pytest.approx(0.0051)


def test_ejendomsvaerdiskat_rates_are_5_1_and_14_promille() -> None:
    # Skatteministeriet, ejendomsskatteloven rates: ESL § 22, stk. 2.
    assert tax.EJENDOMSVAERDISKAT_LOW == pytest.approx(0.0051)
    assert tax.EJENDOMSVAERDISKAT_HIGH == pytest.approx(0.014)


def test_ejendomsvaerdiskat_cutoff_is_9_007_000_per_home() -> None:
    # Skatteministeriet, ejendomsskatteloven rates: ESL § 22, stk. 2.
    assert tax.EJENDOMSVAERDISKAT_CUTOFF == pytest.approx(9_007_000)
