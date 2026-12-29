"""Time series of monthly or yearly values, starting at year 0.

A sequence holds its time points (`ts`, in years) and its values at
those points. Subclasses compute the values; `TotalValues` sums
sequences of either resolution.
"""

from abc import ABC, abstractmethod
from collections.abc import Sequence

import numpy as np
from numpy.typing import NDArray

from .typing_aliases import FloatArray


class PointSequence(ABC):
    """Values at time points; subclasses set `_ts` and `_values`."""

    _ts: FloatArray
    _values: FloatArray

    @abstractmethod
    def _calc_values(self) -> FloatArray:
        pass

    @staticmethod
    def _prepend_zero(np_array: FloatArray) -> FloatArray:
        np_array = np.concatenate([np.array([0.0]), np_array])
        return np_array

    def _monthly_to_yearly(self, monthly_values: FloatArray) -> FloatArray:
        """Sum monthly values into yearly totals.

        `monthly_values` holds one value per monthly time point,
        `12 * n_years + 1`; another length raises ValueError. The value
        at t = 0 is ignored. Returns `n_years + 1` values: 0 at t = 0,
        then year k's total (the sum of its 12 months) at t = k.
        """
        if (len(monthly_values) - 1) % 12 != 0:
            raise ValueError(
                "Length of monthly_values must be 12 * n_years + 1"
            )
        aggregated_values = monthly_values[1:].reshape((-1, 12)).sum(axis=1)
        yearly_values = self._prepend_zero(aggregated_values)
        return yearly_values

    def _yearly_to_monthly(self, yearly_values: FloatArray) -> FloatArray:
        """Spread yearly totals evenly over each year's months.

        `yearly_values` holds one value per yearly time point,
        `n_years + 1`; an empty array raises ValueError. The value at
        t = 0 is ignored. Returns `12 * n_years + 1` values: 0 at t = 0,
        then 1/12 of year k's total in each of its 12 months (t in
        (k - 1, k]).
        """
        if len(yearly_values) == 0:
            raise ValueError("Length of yearly_values must be n_years + 1")
        monthly_values = (1 / 12) * np.ones((12, 1)) * yearly_values[1:]
        monthly_values = monthly_values.flatten(order="F")
        monthly_values = self._prepend_zero(monthly_values)
        return monthly_values

    @property
    def ts(self) -> FloatArray:
        """The time points, in years from the start."""
        return self._ts

    @property
    def values(self) -> FloatArray:
        """The values, one per time point."""
        return self._values


def _check_n_years(n_years: int) -> None:
    if n_years < 0:
        raise ValueError("n_years must be at least 0")


class MonthlySequence(PointSequence):
    """A sequence with `12 * n_years + 1` monthly time points.

    `n_years` must be at least 0; otherwise raises ValueError.
    """

    def __init__(self, n_years: int) -> None:
        _check_n_years(n_years)
        self._ts = np.linspace(0.0, n_years, 12 * n_years + 1)


class YearlySequence(PointSequence):
    """A sequence with `n_years + 1` yearly time points.

    `n_years` must be at least 0; otherwise raises ValueError.
    """

    def __init__(self, n_years: int) -> None:
        _check_n_years(n_years)
        self._ts = np.linspace(0.0, n_years, n_years + 1)


class TotalValues(PointSequence):
    """The sum of sequences, on the union of their time points.

    Between its own points and after its last point, a sequence keeps its
    last value; before its first point it counts as 0. An empty list
    gives no time points and no values.
    """

    def __init__(self, point_sequences: Sequence[PointSequence]) -> None:
        self._point_sequences = point_sequences
        self._ts = self._calc_ts()
        self._values = self._calc_values()

    def _calc_ts(self) -> FloatArray:
        all_ts = np.array([])
        for point_sequence in self._point_sequences:
            all_ts = np.union1d(all_ts, point_sequence.ts)
        return all_ts

    @staticmethod
    def _set_neg_idx_vals_to_zero(
        inds: NDArray[np.intp], interpolated_values: FloatArray
    ) -> FloatArray:
        neg_inds = inds < 0
        interpolated_values[neg_inds] = 0
        return interpolated_values

    def _calc_interpolated_values(self, points: PointSequence) -> FloatArray:
        inds = np.searchsorted(points.ts, self._ts, side="right") - 1
        interpolated_values = points.values[inds]
        interpolated_values = self._set_neg_idx_vals_to_zero(
            inds, interpolated_values
        )
        return interpolated_values

    def _fill_forward(self, all_interpolated_values: FloatArray) -> FloatArray:
        for i, points in enumerate(self._point_sequences):
            interpolated_values = self._calc_interpolated_values(points)
            all_interpolated_values[i] = interpolated_values
        return all_interpolated_values

    def _calc_all_interpolated_values(self) -> FloatArray:
        all_interpolated_values = np.zeros(
            (len(self._point_sequences), len(self._ts))
        )
        all_interpolated_values = self._fill_forward(all_interpolated_values)
        return all_interpolated_values

    def _calc_values(self) -> FloatArray:
        all_interpolated_values = self._calc_all_interpolated_values()
        total_values = all_interpolated_values.sum(axis=0)
        return total_values
