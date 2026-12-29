import numpy as np
import pytest
from numpy.typing import ArrayLike

from dk_home_financing.sequences import (
    MonthlySequence,
    PointSequence,
    TotalValues,
    YearlySequence,
)
from dk_home_financing.typing_aliases import FloatArray

# The base classes are abstract: a subclass computes its values in
# `_calc_values` (docs/architecture.md, Time series). These minimal
# subclasses take their values as given.


class _GivenMonthly(MonthlySequence):
    def __init__(self, n_years: int, values: ArrayLike) -> None:
        super().__init__(n_years)
        self._given = np.array(values, dtype=np.float64)
        self._values = self._calc_values()

    def _calc_values(self) -> FloatArray:
        return self._given


class _GivenYearly(YearlySequence):
    def __init__(self, n_years: int, values: ArrayLike) -> None:
        super().__init__(n_years)
        self._given = np.array(values, dtype=np.float64)
        self._values = self._calc_values()

    def _calc_values(self) -> FloatArray:
        return self._given


class _GivenPoints(PointSequence):
    # PointSequence docstring: "subclasses set `_ts` and `_values`".
    def __init__(self, ts: ArrayLike, values: ArrayLike) -> None:
        self._ts = np.array(ts, dtype=np.float64)
        self._given = np.array(values, dtype=np.float64)
        self._values = self._calc_values()

    def _calc_values(self) -> FloatArray:
        return self._given


# MonthlySequence


def test_monthly_sequence_has_twelve_points_per_year_plus_the_start() -> None:
    # 12 * 3 + 1 = 37.
    sequence = _GivenMonthly(3, np.zeros(37))
    assert sequence.ts.shape == (37,)


def test_monthly_time_points_are_months_in_years_from_zero() -> None:
    # 0, 1/12, 2/12, ..., 24/12 = 2 years.
    sequence = _GivenMonthly(2, np.zeros(25))
    np.testing.assert_allclose(sequence.ts, np.arange(25) / 12)


def test_monthly_sequence_of_zero_years_has_only_the_start() -> None:
    # 12 * 0 + 1 = 1 point, at year 0.
    sequence = _GivenMonthly(0, [0.0])
    np.testing.assert_allclose(sequence.ts, [0.0])


def test_monthly_sequence_rejects_a_negative_number_of_years() -> None:
    # Matching the message shows the project's check fires, not NumPy's
    # own ValueError for a negative linspace length (12 * -1 + 1 = -11).
    with pytest.raises(ValueError, match="at least 0"):
        _GivenMonthly(-1, [])


# YearlySequence


def test_yearly_sequence_has_one_point_per_year_plus_the_start() -> None:
    sequence = _GivenYearly(5, np.zeros(6))
    assert sequence.ts.shape == (6,)


def test_yearly_time_points_are_whole_years_from_zero() -> None:
    sequence = _GivenYearly(3, np.zeros(4))
    np.testing.assert_allclose(sequence.ts, [0.0, 1.0, 2.0, 3.0])


def test_yearly_sequence_of_zero_years_has_only_the_start() -> None:
    sequence = _GivenYearly(0, [0.0])
    np.testing.assert_allclose(sequence.ts, [0.0])


def test_yearly_sequence_rejects_a_negative_number_of_years() -> None:
    with pytest.raises(ValueError, match="at least 0"):
        _GivenYearly(-1, [])


# TotalValues


def test_total_of_one_sequence_equals_that_sequence() -> None:
    sequence = _GivenYearly(2, [1.0, 2.0, 3.0])
    total = TotalValues([sequence])
    np.testing.assert_allclose(total.ts, [0.0, 1.0, 2.0])
    np.testing.assert_allclose(total.values, [1.0, 2.0, 3.0])


def test_sequences_on_the_same_points_are_summed_pointwise() -> None:
    total = TotalValues(
        [
            _GivenYearly(2, [1.0, 2.0, 3.0]),
            _GivenYearly(2, [10.0, 20.0, 30.0]),
        ]
    )
    np.testing.assert_allclose(total.values, [11.0, 22.0, 33.0])


def test_total_time_points_are_the_union_of_the_sequences_points() -> None:
    # Monthly over 1 year: 0, 1/12, ..., 1; yearly over 2 years: 0, 1, 2.
    # The union is the 13 monthly points followed by year 2.
    total = TotalValues(
        [_GivenMonthly(1, np.zeros(13)), _GivenYearly(2, [0.0, 0.0, 0.0])]
    )
    expected = np.concatenate([np.arange(13) / 12, [2.0]])
    np.testing.assert_allclose(total.ts, expected)


def test_yearly_value_is_held_through_the_months_until_the_next_year() -> None:
    # The yearly sequence has 5 at year 0 and 7 at year 1; on the monthly
    # points between them it keeps 5.
    total = TotalValues(
        [_GivenMonthly(1, np.zeros(13)), _GivenYearly(1, [5.0, 7.0])]
    )
    np.testing.assert_allclose(total.values, [5.0] * 12 + [7.0])


def test_monthly_and_yearly_sequences_sum_on_the_monthly_points() -> None:
    # Monthly values k for month k = 0..12. The yearly 100 is held for
    # months 0..11 (100 + k), and the yearly 200 at month 12 (200 + 12).
    total = TotalValues(
        [
            _GivenMonthly(1, np.arange(13, dtype=np.float64)),
            _GivenYearly(1, [100.0, 200.0]),
        ]
    )
    expected = [100.0 + k for k in range(12)] + [212.0]
    np.testing.assert_allclose(total.values, expected)


def test_sequence_counts_as_zero_before_its_first_point() -> None:
    # The late sequence starts at year 1, so at year 0 only the yearly 1
    # counts: [1 + 0, 1 + 5, 1 + 6].
    late = _GivenPoints(ts=[1.0, 2.0], values=[5.0, 6.0])
    total = TotalValues([_GivenYearly(2, [1.0, 1.0, 1.0]), late])
    np.testing.assert_allclose(total.values, [1.0, 6.0, 7.0])


def test_value_is_held_between_points_off_the_yearly_grid() -> None:
    # Points at 0, 0.5 and 1 against the yearly 0 and 1: the yearly value
    # at 0 (10) is held at 0.5, and the other sequence's own value at 0.5
    # (2) counts there: [10 + 1, 10 + 2, 20 + 3].
    off_grid = _GivenPoints(ts=[0.0, 0.5, 1.0], values=[1.0, 2.0, 3.0])
    total = TotalValues([_GivenYearly(1, [10.0, 20.0]), off_grid])
    np.testing.assert_allclose(total.ts, [0.0, 0.5, 1.0])
    np.testing.assert_allclose(total.values, [11.0, 12.0, 23.0])


def test_sequence_keeps_its_last_value_after_its_last_point() -> None:
    # The short sequence ends at year 1 with 2; at year 2 it still counts
    # 2: [1 + 10, 2 + 20, 2 + 30].
    total = TotalValues(
        [_GivenYearly(1, [1.0, 2.0]), _GivenYearly(2, [10.0, 20.0, 30.0])]
    )
    np.testing.assert_allclose(total.ts, [0.0, 1.0, 2.0])
    np.testing.assert_allclose(total.values, [11.0, 22.0, 32.0])


def test_total_of_no_sequences_has_no_time_points_and_no_values() -> None:
    total = TotalValues([])
    assert total.ts.shape == (0,)
    assert total.values.shape == (0,)


# PointSequence._monthly_to_yearly and _yearly_to_monthly
#
# Protected on purpose: they are the subclass interface, so they are
# specified by their docstrings and called here on a minimal subclass.


def _any_sequence() -> PointSequence:
    # Both conversions depend only on their argument, not on the instance.
    return _GivenPoints(ts=[0.0], values=[0.0])


def test_monthly_to_yearly_sums_each_years_twelve_months() -> None:
    # Year 1 holds months 1..12 with values 1..12: 1 + ... + 12 = 78.
    # Year 2 holds months 13..24 with value 10 each: 12 * 10 = 120.
    monthly = np.concatenate([[0.0], np.arange(1.0, 13.0), np.full(12, 10.0)])
    yearly = _any_sequence()._monthly_to_yearly(monthly)
    np.testing.assert_allclose(yearly, [0.0, 78.0, 120.0])


def test_monthly_to_yearly_has_n_years_plus_one_values() -> None:
    # 12 * 3 + 1 = 37 monthly values -> 3 + 1 = 4 yearly values.
    yearly = _any_sequence()._monthly_to_yearly(np.ones(37))
    assert yearly.shape == (4,)


def test_monthly_to_yearly_ignores_the_value_at_t_zero() -> None:
    # The 1000 at t = 0 is in no year: the output starts at 0 and
    # year 1 is 12 * 1 = 12.
    monthly = np.concatenate([[1000.0], np.ones(12)])
    yearly = _any_sequence()._monthly_to_yearly(monthly)
    np.testing.assert_allclose(yearly, [0.0, 12.0])


def test_monthly_to_yearly_of_zero_years_is_a_single_zero() -> None:
    # 12 * 0 + 1 = 1 monthly value -> 0 + 1 = 1 yearly value, 0 at t = 0.
    yearly = _any_sequence()._monthly_to_yearly(np.array([5.0]))
    np.testing.assert_allclose(yearly, [0.0])


@pytest.mark.parametrize(
    "length",
    [
        0,  # empty: not 12 * n + 1 for any n >= 0
        12,  # one year without the t = 0 value
        14,  # one year plus one month too many
        24,  # 12 * 2, one short of 25
    ],
)
def test_monthly_to_yearly_rejects_a_length_other_than_12_n_plus_1(
    length: int,
) -> None:
    with pytest.raises(ValueError, match=r"12 \* n_years \+ 1"):
        _any_sequence()._monthly_to_yearly(np.ones(length))


def test_yearly_to_monthly_spreads_each_year_evenly_over_its_months() -> None:
    # Year 1's 120 gives 120 / 12 = 10 in months 1..12; year 2's 24 gives
    # 24 / 12 = 2 in months 13..24.
    yearly = np.array([0.0, 120.0, 24.0])
    monthly = _any_sequence()._yearly_to_monthly(yearly)
    expected = np.concatenate([[0.0], np.full(12, 10.0), np.full(12, 2.0)])
    np.testing.assert_allclose(monthly, expected)


def test_yearly_to_monthly_has_12_n_years_plus_one_values() -> None:
    # 3 + 1 = 4 yearly values -> 12 * 3 + 1 = 37 monthly values.
    monthly = _any_sequence()._yearly_to_monthly(np.ones(4))
    assert monthly.shape == (37,)


def test_yearly_to_monthly_ignores_the_value_at_t_zero() -> None:
    # The 1000 at t = 0 is spread nowhere: the output starts at 0 and
    # year 1's 12 gives 12 / 12 = 1 in each of its months.
    yearly = np.array([1000.0, 12.0])
    monthly = _any_sequence()._yearly_to_monthly(yearly)
    np.testing.assert_allclose(monthly, [0.0] + [1.0] * 12)


def test_yearly_to_monthly_of_zero_years_is_a_single_zero() -> None:
    # 0 + 1 = 1 yearly value -> 12 * 0 + 1 = 1 monthly value, 0 at t = 0.
    monthly = _any_sequence()._yearly_to_monthly(np.array([5.0]))
    np.testing.assert_allclose(monthly, [0.0])


def test_yearly_to_monthly_rejects_empty_values() -> None:
    # Even zero years has 0 + 1 = 1 value, so empty is no valid length.
    with pytest.raises(ValueError, match=r"n_years \+ 1"):
        _any_sequence()._yearly_to_monthly(np.array([]))


def test_spreading_then_summing_returns_the_yearly_totals() -> None:
    # Each year's 12 months of total / 12 sum back to the total; t = 0
    # becomes 0 because both conversions ignore it.
    yearly = np.array([7.0, 120.0, -36.0, 0.5])
    sequence = _any_sequence()
    round_trip = sequence._monthly_to_yearly(
        sequence._yearly_to_monthly(yearly)
    )
    np.testing.assert_allclose(round_trip, [0.0, 120.0, -36.0, 0.5])
