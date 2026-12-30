"""Danish tax rates and the two-bracket tax.

Rates are those of 2026; municipal rates are those of Copenhagen. The
comments name the law or source of each figure. Amounts are per person,
and callers multiply them by the number of adults (ADR 0003), except the
ejendomsværdiskat cutoff, which is per home. Callers index the cutoffs
(ADR 0004).
"""

import numpy as np

from .typing_aliases import FloatArray


# Personskatteloven (PSL) rates and limits for 2026, by Skatteministeriet:
# https://svmn.dk/tal-og-metode/satser/satser-og-beloebsgraenser-i-lovgivningen/personskatteloven
_BUNDSKAT = 0.1201
# For Copenhagen (2026): Danmarks Statistik, table PSKAT, "Kommunal
# udskrivningsprocent" (https://www.statistikbanken.dk/PSKAT)
_KOMMUNESKAT = 0.2339

# Value of the deduction for negative net capital income: kommuneskat,
# plus 8 points on the first 50,000 per person (PSL § 11, not indexed).
INTEREST_DEDUCTION_CUTOFF = 50_000
INTEREST_DEDUCTION_RATE_BELOW_CUTOFF = _KOMMUNESKAT + 0.08
INTEREST_DEDUCTION_RATE_ABOVE_CUTOFF = _KOMMUNESKAT
CAPITAL_TAX_RATE = _BUNDSKAT + _KOMMUNESKAT
# Tax on aktieindkomst (PSL § 8 a, stk. 1 and 2; same page as bundskat)
EQUITY_TAX_RATE_LOW = 0.27
EQUITY_TAX_RATE_HIGH = 0.42
# Per person (2026). The model indexes it yearly by
# Config.equity_tax_cutoff_growth_rate.
EQUITY_TAX_CUTOFF = 79_400

# For Copenhagen (2026): table PSKAT, "Grundskyldspromille"
GRUNDSKYLD = 0.0051

# Ejendomsskatteloven § 22, stk. 2 (lov nr. 678 af 2023,
# https://www.retsinformation.dk/eli/lta/2023/678)
EJENDOMSVAERDISKAT_LOW = 0.0051
EJENDOMSVAERDISKAT_HIGH = 0.014
# Per home, not per owner. 9.2M at 2024 level, adjusted every second year
# by a national home value index (same section). 2026-2027 value by
# Skatteministeriet:
# https://svmn.dk/tal-og-metode/satser/satser-og-beloebsgraenser-i-lovgivningen/ejendomsskatteloven
# The model indexes it yearly by Config.national_home_price_growth_rate.
EJENDOMSVAERDISKAT_CUTOFF = 9_007_000


def calc_bracket_taxes(
    cutoff: float | FloatArray,
    low_rate: float,
    high_rate: float,
    taxable_values: FloatArray,
) -> FloatArray:
    """Tax each value at `low_rate` up to `cutoff`, `high_rate` above.

    `cutoff` is a scalar or one cutoff per value. A negative value gives
    a negative tax at `low_rate`.
    """
    low_bracket_values = np.minimum(taxable_values, cutoff)
    high_bracket_values = np.maximum(taxable_values - cutoff, 0.0)
    low_taxes = low_rate * low_bracket_values
    high_taxes = high_rate * high_bracket_values
    taxes = low_taxes + high_taxes
    return taxes
