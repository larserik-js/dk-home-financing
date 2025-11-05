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
                'Length of monthly_values must be 12 * n_years + 1'
            )
        aggregated_values = monthly_values[1:].reshape((-1,12)).sum(axis=1)
        yearly_values = self._prepend_zero(aggregated_values)
        return yearly_values

    def _yearly_to_monthly(self, yearly_values):
        monthly_values = (
            (1/12) * np.ones((12,1)) * yearly_values[1:]
        )
        monthly_values = monthly_values.flatten(order='F')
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
        inds = np.searchsorted(points.ts, self._ts, side='right') - 1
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


def _get_net_init_val(init_val, trade_fee):
    net_init_val = init_val - trade_fee
    return net_init_val
    

def _get_gross_vals(net_init_val, yearly_funds, eff_interest, ts):
    gross_vals = (
            ((yearly_funds + net_init_val * eff_interest) *
            np.exp(eff_interest * ts)
            - yearly_funds) / eff_interest
    )
    return gross_vals


def _get_eff_interest(interest, tax):
    eff_interest = interest * (1 - tax)
    print(f'Interest: {interest:.4f} (nominal), {eff_interest:.4f} (effective)')
    return eff_interest


def get_final_mask(ts, years):
    adjusted_ts = ts - years
    mask = adjusted_ts > 0

    # Adjust so that the "dip" in the realized curve becomes visible
    mask[np.argmax(mask)] = False

    return mask


def _freeze(vals, final_mask):
    final_idx = np.argmax(final_mask)
    final_val = vals[final_idx]
    
    vals[final_mask] = final_val
    return vals


def get_realized_vals(ts, init_val, funds, trade_fee, interest, stocks_tax,
                      years, final_mask):
    net_init_val = _get_net_init_val(init_val, trade_fee)
    gross_vals = _get_gross_vals(net_init_val, funds, interest, ts)
    returns = gross_vals - net_init_val
    realized_taxes = returns * stocks_tax * np.heaviside(ts - years, 0)
    vals = gross_vals - realized_taxes
    vals = _freeze(vals, final_mask)
    return vals


def get_notional_vals(ts, init_val, funds, trade_fee, interest, tax,
                      final_mask):
    net_init_val = _get_net_init_val(init_val, trade_fee)
    eff_interest = _get_eff_interest(interest, tax)

    vals = _get_gross_vals(net_init_val, funds, eff_interest, ts)
    vals = _freeze(vals, final_mask)
    return vals


def plot(ts, vals, final_mask, ax, color, label):
    ax.plot(ts[~final_mask], vals[~final_mask], c=color, label=label)
    ax.plot(ts[final_mask], vals[final_mask], c=color, ls='--')
    return ax


def format(fig, ax):
    ax.set_ylim(bottom=0)
    ax.set_xlabel('Years')
    ax.set_ylabel('Portfolio value (DKK)')
    ax.legend(loc='best')
    fig.tight_layout()
    return fig, ax
