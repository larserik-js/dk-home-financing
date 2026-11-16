from abc import ABC, abstractmethod

import numpy as np


class _PointSequence(ABC):
    @abstractmethod
    def _calc_values(self):
        pass

    @staticmethod
    def _prepend_zero(np_array):
        np_array = np.concatenate([np.array([0.0]), np_array])
        return np_array

    def _monthly_to_yearly(self, monthly_values):
        if (len(monthly_values) - 1) % 12 != 0:
            raise ValueError(
                "Length of monthly_values must be 12 * n_years + 1"
            )
        aggregated_values = monthly_values[1:].reshape((-1, 12)).sum(axis=1)
        yearly_values = self._prepend_zero(aggregated_values)
        return yearly_values

    def _yearly_to_monthly(self, yearly_values):
        monthly_values = (1 / 12) * np.ones((12, 1)) * yearly_values[1:]
        monthly_values = monthly_values.flatten(order="F")
        monthly_values = self._prepend_zero(monthly_values)
        return monthly_values

    @property
    def ts(self):
        return self._ts

    @property
    def values(self):
        return self._values


class ContinuousSequence(_PointSequence):
    def __init__(self, n_years):
        self._ts = np.linspace(0.0, n_years, 1000)


class MonthlySequence(_PointSequence):
    def __init__(self, n_years):
        self._ts = np.linspace(0.0, n_years, 12 * n_years + 1)


class YearlySequence(_PointSequence):
    def __init__(self, n_years):
        self._ts = np.linspace(0.0, n_years, n_years + 1)


class TotalValues(_PointSequence):
    def __init__(self, point_sequences):
        self._point_sequences = point_sequences
        self._ts = self._calc_ts()
        self._values = self._calc_values()

    def _calc_ts(self):
        all_ts = np.array([])
        for point_sequence in self._point_sequences:
            all_ts = np.union1d(all_ts, point_sequence.ts)
        return all_ts

    @staticmethod
    def _set_neg_idx_vals_to_zero(inds, interpolated_values):
        neg_inds = inds < 0
        interpolated_values[neg_inds] = 0
        return interpolated_values

    def _calc_interpolated_values(self, points):
        inds = np.searchsorted(points.ts, self._ts, side="right") - 1
        interpolated_values = points.values[inds]
        interpolated_values = self._set_neg_idx_vals_to_zero(
            inds, interpolated_values
        )
        return interpolated_values

    def _fill_forward(self, all_interpolated_values):
        for i, points in enumerate(self._point_sequences):
            interpolated_values = self._calc_interpolated_values(points)
            all_interpolated_values[i] = interpolated_values
        return all_interpolated_values

    def _calc_all_interpolated_values(self):
        all_interpolated_values = np.zeros(
            (len(self._point_sequences), len(self._ts))
        )
        all_interpolated_values = self._fill_forward(all_interpolated_values)
        return all_interpolated_values

    def _calc_values(self):
        all_interpolated_values = self._calc_all_interpolated_values()
        total_values = all_interpolated_values.sum(axis=0)
        return total_values
