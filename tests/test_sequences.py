import numpy as np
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
