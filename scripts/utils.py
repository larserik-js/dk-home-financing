import numpy as np


_BUNDSKAT = 0.1201
_KOMMUNESKAT = 0.235 # For Copenhagen (2025)

EQUITY_TAX_RATE_LOW = 0.27
EQUITY_TAX_RATE_HIGH = 0.42
CAPITAL_TAX_RATE_NEG = _KOMMUNESKAT + 0.08
CAPITAL_TAX_RATE = _BUNDSKAT + _KOMMUNESKAT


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
