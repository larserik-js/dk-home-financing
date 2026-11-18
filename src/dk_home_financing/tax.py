import numpy as np

from .typing_aliases import FloatArray


_BUNDSKAT = 0.1201
_KOMMUNESKAT = 0.2339  # For Copenhagen (2026)

# Value of the deduction for negative net capital income: kommuneskat,
# plus 8 points on the first 50,000 per person (PSL § 11, not indexed).
INTEREST_DEDUCTION_CUTOFF = 50_000
INTEREST_DEDUCTION_RATE_BELOW_CUTOFF = _KOMMUNESKAT + 0.08
INTEREST_DEDUCTION_RATE_ABOVE_CUTOFF = _KOMMUNESKAT
CAPITAL_TAX_RATE = _BUNDSKAT + _KOMMUNESKAT
EQUITY_TAX_RATE_LOW = 0.27
EQUITY_TAX_RATE_HIGH = 0.42
EQUITY_TAX_CUTOFF = 79_400  # Per person (2026)

GRUNDSKYLD = 0.0051  # For Copenhagen (2026)

# 2024 tax reform
EJENDOMSVAERDISKAT_LOW = 0.0051
EJENDOMSVAERDISKAT_HIGH = 0.014
# 9.2M at 2024 level, adjusted every second year by an owner-occupied
# home value index (ESL § 22). 2026-2027 value per Nordea and lex.dk;
# no official publication found.
EJENDOMSVAERDISKAT_CUTOFF = 9_007_000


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
