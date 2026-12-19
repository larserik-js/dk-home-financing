import pytest

from dk_home_financing.realkredit import (
    BIDRAG_BRACKET_TOPS,
    BIDRAG_RATES,
    EKSPEDITIONSGEBYR,
    KURSSIKRING_RATE,
    KURSSKAERING_RATE,
    KURSTAB_RATE,
    KURTAGE_RATE,
    LAWYER_FEES,
    TINGLYSNINGSAFGIFT_FIXED,
    TINGLYSNINGSAFGIFT_RATE,
    TINGLYSNINGSAFGIFT_REDUCTION,
    RealkreditLoan,
    RealkreditLoanFees,
)

# Home price 10M and loan 5M (the Config defaults): loan-to-value 0.5.
HOME_PRICE = 1e7
LOAN = 5e6
NOMINAL_RATE = 0.04


def _bidrag(loan_amount: float, home_price: float = HOME_PRICE) -> float:
    # interest_rate_with_bidrag is "the nominal interest rate plus
    # bidrag", so bidrag is the difference.
    loan = RealkreditLoan(loan_amount, home_price, NOMINAL_RATE)
    return loan.interest_rate_with_bidrag - NOMINAL_RATE


# RealkreditLoan: loan-to-value ratio and down payment


def test_loan_to_value_ratio_is_the_loan_divided_by_the_home_price() -> None:
    # 5M / 10M = 0.5.
    loan = RealkreditLoan(LOAN, HOME_PRICE, NOMINAL_RATE)
    assert loan.loan_to_value_ratio == pytest.approx(0.5)


def test_down_payment_is_the_home_price_minus_the_loan() -> None:
    # 10M - 5M = 5M.
    loan = RealkreditLoan(LOAN, HOME_PRICE, NOMINAL_RATE)
    assert loan.down_payment == pytest.approx(5e6)


def test_a_zero_loan_leaves_the_whole_price_as_down_payment() -> None:
    loan = RealkreditLoan(0.0, HOME_PRICE, NOMINAL_RATE)
    assert loan.down_payment == pytest.approx(HOME_PRICE)


# RealkreditLoan: bidrag


@pytest.mark.parametrize("loan_to_value_ratio", [0.3, 0.5, 0.7, 0.9])
def test_bidrag_depends_only_on_the_loan_to_value_ratio(
    loan_to_value_ratio: float,
) -> None:
    # Module docstring: bidrag is set from the initial loan-to-value
    # ratio, so halving both the price and the loan keeps it.
    full = _bidrag(loan_to_value_ratio * HOME_PRICE, HOME_PRICE)
    half = _bidrag(loan_to_value_ratio * HOME_PRICE / 2, HOME_PRICE / 2)
    assert half == pytest.approx(full)


def test_bidrag_does_not_depend_on_the_nominal_rate() -> None:
    low = RealkreditLoan(LOAN, HOME_PRICE, nominal_interest_rate=0.02)
    high = RealkreditLoan(LOAN, HOME_PRICE, nominal_interest_rate=0.05)
    assert low.interest_rate_with_bidrag - 0.02 == pytest.approx(
        high.interest_rate_with_bidrag - 0.05
    )


@pytest.mark.parametrize("loan_to_value_ratio", [0.9, 1.0])
def test_a_share_above_80_percent_carries_no_bidrag(
    loan_to_value_ratio: float,
) -> None:
    # Above 80 % the brackets hold the same amounts as at exactly 80 %,
    # and the extra share has rate 0. The weighted average therefore
    # equals the 80 % bidrag times 0.8 / ratio, e.g. 0.8 / 0.9 at 90 %.
    bidrag_at_80 = _bidrag(0.8 * HOME_PRICE)
    bidrag = _bidrag(loan_to_value_ratio * HOME_PRICE)
    assert bidrag == pytest.approx(bidrag_at_80 * 0.8 / loan_to_value_ratio)


def test_a_zero_loan_has_no_bidrag() -> None:
    # RealkreditLoan docstring: "A zero loan has no bidrag."
    loan = RealkreditLoan(0.0, HOME_PRICE, NOMINAL_RATE)
    assert loan.interest_rate_with_bidrag == pytest.approx(NOMINAL_RATE)


# RealkreditLoan: fees


def test_loan_fees_are_the_fees_of_its_loan_amount() -> None:
    # RealkreditLoan.fees: "The one-off fees; see `RealkreditLoanFees`."
    loan = RealkreditLoan(LOAN, HOME_PRICE, NOMINAL_RATE)
    assert loan.fees == pytest.approx(RealkreditLoanFees(LOAN).tot_fees)


def test_a_zero_loan_has_no_fees() -> None:
    loan = RealkreditLoan(0.0, HOME_PRICE, NOMINAL_RATE)
    assert loan.fees == pytest.approx(0.0)


# RealkreditLoanFees


def test_fees_of_a_zero_loan_amount_are_zero() -> None:
    # RealkreditLoanFees docstring: "0 if the loan amount is 0", even
    # though ekspeditionsgebyr and lawyer fees are otherwise fixed.
    assert RealkreditLoanFees(0.0).tot_fees == pytest.approx(0.0)


# Figures stated as assumptions. The bidrag brackets and rates, kurstab,
# kursskæring and the fees are public module constants that may change,
# so these tests check how the constants combine, not their values.


def test_bidrag_is_the_lowest_rate_when_all_of_the_loan_is_in_it() -> None:
    # Loan-to-value halfway to the top of the lowest bracket: the whole
    # loan is in that bracket, so its weight is 1.
    ratio = BIDRAG_BRACKET_TOPS[0] / 2
    assert _bidrag(ratio * HOME_PRICE) == pytest.approx(BIDRAG_RATES[0])


def test_bidrag_spanning_two_brackets_is_weighted_by_the_loan_share() -> None:
    # Loan-to-value halfway between the tops of the first two brackets:
    # the share up to the first top carries the first rate, the rest the
    # second, each weighted by its share of the loan.
    low_top, mid_top = BIDRAG_BRACKET_TOPS[0], BIDRAG_BRACKET_TOPS[1]
    ratio = (low_top + mid_top) / 2
    expected = (
        low_top * BIDRAG_RATES[0] + (ratio - low_top) * BIDRAG_RATES[1]
    ) / ratio
    assert _bidrag(ratio * HOME_PRICE) == pytest.approx(expected)


def test_bidrag_at_the_top_weights_each_bracket_by_its_width() -> None:
    # Loan-to-value exactly at the top of the highest bracket: each
    # bracket is full, so its share of the loan is its width over the
    # ratio.
    ratio = BIDRAG_BRACKET_TOPS[-1]
    bottoms = [0.0, *BIDRAG_BRACKET_TOPS[:-1]]
    expected = (
        sum(
            (top - bottom) * rate
            for bottom, top, rate in zip(
                bottoms, BIDRAG_BRACKET_TOPS, BIDRAG_RATES, strict=True
            )
        )
        / ratio
    )
    assert _bidrag(ratio * HOME_PRICE) == pytest.approx(expected)


def test_init_principal_is_the_loan_plus_kurstab_and_kursskaering() -> None:
    # Kurstab and kursskæring are shares of the nominal loan amount.
    loan = RealkreditLoan(LOAN, HOME_PRICE, NOMINAL_RATE)
    assert loan.init_principal == pytest.approx(
        LOAN + KURSTAB_RATE * LOAN + KURSSKAERING_RATE * LOAN
    )


def test_fees_are_the_sum_of_the_five_one_off_fees() -> None:
    # Reduced tinglysningsafgift + ekspeditionsgebyr + kurtage + kurssikring
    # + lawyer fees. Tinglysningsafgift, kurtage and kurssikring depend on
    # the nominal loan amount; the other two are fixed.
    # Spec gap: no docstring or comment says how the reduction factor is
    # applied; this assumes the afgift is multiplied by it.
    tinglysningsafgift = TINGLYSNINGSAFGIFT_REDUCTION * (
        TINGLYSNINGSAFGIFT_FIXED + TINGLYSNINGSAFGIFT_RATE * LOAN
    )
    expected = (
        tinglysningsafgift
        + EKSPEDITIONSGEBYR
        + KURTAGE_RATE * LOAN
        + KURSSIKRING_RATE * LOAN
        + LAWYER_FEES
    )
    assert RealkreditLoanFees(LOAN).tot_fees == pytest.approx(expected)
