"""A Danish realkredit (mortgage) loan: bidrag, kurstab and fees.

All costs are paid once when the loan is taken, except bidrag, which is
added to the interest rate. Bidrag is set from the initial loan-to-value
ratio.
"""

import numpy as np

from .typing_aliases import FloatArray

# Bidrag per loan-to-value bracket: up to 40 %, 40-60 % and 60-80 %.
_BIDRAG_BRACKET_TOPS = np.array([0.4, 0.6, 0.8])
_BIDRAG_RATES = np.array([0.0033, 0.008, 0.01])

# Shares of the nominal loan amount added to the principal.
_KURSTAB_RATE = 0.02
_KURSSKAERING_RATE = 0.0025

# Tinglysningsafgift, 2026 rates (Skattestyrelsen: the variable rate on
# pant i fast ejendom fell from 1.45 % to 1.25 % on 1 January 2026; the
# fixed fee is unchanged). The reduction factor is unsourced (see ROADMAP).
_TINGLYSNINGSAFGIFT_FIXED = 1825
_TINGLYSNINGSAFGIFT_RATE = 0.0125
_TINGLYSNINGSAFGIFT_REDUCTION = 0.25

# Other fees, in DKK or as shares of the nominal loan amount.
_EKSPEDITIONSGEBYR = 9000
_LAWYER_FEES = 8000
_KURTAGE_RATE = 0.0015
_KURSSIKRING_RATE = 0.005


class RealkreditLoanFees:
    """The one-off fees of a loan: 0 if the loan amount is 0.

    Tinglysningsafgift, kurtage and kurssikring depend on the nominal
    loan amount; ekspeditionsgebyr and lawyer fees are fixed.
    """

    def __init__(self, nominal_loan_amount: float) -> None:
        self._nominal_loan_amount = nominal_loan_amount
        self._tinglysningsafgift = self._calc_tinglysningsafgift()
        self._ekspeditionsgebyr = _EKSPEDITIONSGEBYR
        self._kurtage = self._calc_kurtage()
        self._kurssikring = self._calc_kurssikring()
        self._lawyer_fees = _LAWYER_FEES
        self._tot_fees = self._calc_tot_fees()

    def _calc_tinglysningsafgift(self) -> float:
        tinglysningsafgift = (
            _TINGLYSNINGSAFGIFT_FIXED
            + _TINGLYSNINGSAFGIFT_RATE * self._nominal_loan_amount
        )
        reduced_tinglysningsafgift = (
            _TINGLYSNINGSAFGIFT_REDUCTION * tinglysningsafgift
        )
        return reduced_tinglysningsafgift

    def _calc_kurtage(self) -> float:
        kurtage = _KURTAGE_RATE * self._nominal_loan_amount
        return kurtage

    def _calc_kurssikring(self) -> float:
        kurssikring = _KURSSIKRING_RATE * self._nominal_loan_amount
        return kurssikring

    def _calc_tot_fees(self) -> float:
        if not np.isclose(self._nominal_loan_amount, 0.0):
            tot_fees = (
                self._tinglysningsafgift
                + self._ekspeditionsgebyr
                + self._kurtage
                + self._kurssikring
                + self._lawyer_fees
            )
        else:
            tot_fees = 0.0
        return tot_fees

    @property
    def tot_fees(self) -> float:
        """The sum of all fees."""
        return self._tot_fees


class RealkreditLoan:
    """A realkredit loan of `loan_amount` on a home of `home_price`.

    Bidrag is the average of the bracket rates, weighted by the share of
    the loan in each loan-to-value bracket; a share above 80 % carries
    no bidrag. A zero loan has no bidrag.
    """

    def __init__(
        self,
        loan_amount: float,
        home_price: float,
        nominal_interest_rate: float,
    ) -> None:
        self._nominal_loan_amount = loan_amount
        self._loan_to_value_ratio = loan_amount / home_price
        self._down_payment = home_price - self._nominal_loan_amount
        self._bidrag = self._calc_bidrag()
        self._kurstab = self._calc_kurstab()
        self._kursskaering = self._calc_kursskaering()
        self._expenses = self._calc_expenses()
        self._init_principal = self._calc_init_principal()
        self._fees = RealkreditLoanFees(self._nominal_loan_amount).tot_fees
        self._nominal_interest_rate = nominal_interest_rate
        self._interest_rate_with_bidrag = (
            self._calc_interest_rate_with_bidrag()
        )

    def _calc_bracket_weights(self) -> FloatArray:
        brackets = _BIDRAG_BRACKET_TOPS
        if np.isclose(self._loan_to_value_ratio, 0.0):
            return np.zeros_like(brackets)
        diffs = np.diff(brackets, prepend=0.0)
        residuals = np.maximum(
            self._loan_to_value_ratio
            - np.array([0.0, brackets[0], brackets[1]]),
            0.0,
        )
        values = np.minimum(diffs, residuals)
        weights = values / self._loan_to_value_ratio
        return weights

    def _calc_bidrag(self) -> float:
        weights = self._calc_bracket_weights()
        bidrag = np.sum(weights * _BIDRAG_RATES)
        return bidrag

    def _calc_interest_rate_with_bidrag(self) -> float:
        interest_rate_with_bidrag = self._nominal_interest_rate + self._bidrag
        return interest_rate_with_bidrag

    def _calc_kurstab(self) -> float:
        kurstab = _KURSTAB_RATE * self._nominal_loan_amount
        return kurstab

    def _calc_kursskaering(self) -> float:
        kursskaering = _KURSSKAERING_RATE * self._nominal_loan_amount
        return kursskaering

    def _calc_expenses(self) -> float:
        expenses = self._kurstab + self._kursskaering
        return expenses

    def _calc_init_principal(self) -> float:
        return self._nominal_loan_amount + self._expenses

    @property
    def loan_to_value_ratio(self) -> float:
        """The loan amount divided by the home price."""
        return self._loan_to_value_ratio

    @property
    def down_payment(self) -> float:
        """The home price minus the loan amount."""
        return self._down_payment

    @property
    def init_principal(self) -> float:
        """The loan amount plus kurstab and kursskæring."""
        return self._init_principal

    @property
    def fees(self) -> float:
        """The one-off fees; see `RealkreditLoanFees`."""
        return self._fees

    @property
    def interest_rate_with_bidrag(self) -> float:
        """The nominal interest rate plus bidrag."""
        return self._interest_rate_with_bidrag
