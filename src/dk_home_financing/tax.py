import numpy as np

from .typing_aliases import FloatArray


_BUNDSKAT = 0.1201
_KOMMUNESKAT = 0.2339  # For Copenhagen (2026)

CAPITAL_TAX_RATE_NEG = _KOMMUNESKAT + 0.08
CAPITAL_TAX_RATE = _BUNDSKAT + _KOMMUNESKAT
EQUITY_TAX_RATE_LOW = 0.27
EQUITY_TAX_RATE_HIGH = 0.42
EQUITY_TAX_CUTOFF = 79_400  # Per person (2026)

GRUNDSKYLD = 0.0051  # For Copenhagen (2026)

# 2024 tax reform
EJENDOMSVAERDISKAT_LOW = 0.0051  # Up to 9.200.000 DKK
EJENDOMSVAERDISKAT_HIGH = 0.014  # Above 9.200.000 DKK


def calc_bracket_taxes(
    cutoff: float,
    low_rate: float,
    high_rate: float,
    taxable_values: FloatArray,
) -> FloatArray:
    low_bracket_values = np.minimum(taxable_values, cutoff)
    high_bracket_values = np.maximum(taxable_values - cutoff, 0.0)
    low_taxes = low_rate * low_bracket_values
    high_taxes = high_rate * high_bracket_values
    taxes = low_taxes + high_taxes
    return taxes
