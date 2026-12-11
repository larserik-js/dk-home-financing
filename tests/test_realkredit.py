import pytest

from dk_home_financing.realkredit import RealkreditLoan, RealkreditLoanFees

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


# Behaviors and figures without a public spec. The bidrag of a zero loan
# is unspecified (a weighted average over no loan), and the figures below
# (bidrag brackets and rates, kurstab, kursskæring and the fees) live only
# in private constants, mostly without a cited source. Kept until the spec
# exists (ROADMAP.md); then replaced by tests against the specified
# values.


def test_a_zero_loan_has_no_bidrag() -> None:
    loan = RealkreditLoan(0.0, HOME_PRICE, NOMINAL_RATE)
    assert loan.interest_rate_with_bidrag == pytest.approx(NOMINAL_RATE)


@pytest.mark.parametrize(
    "loan_amount, expected_bidrag",
    [
        # All of the loan is in the lowest bracket (up to 40 %).
        (3e6, 0.0033),
        # 40 % at 0.33 %, 10 % at 0.8 %, weighted by share of the loan.
        (5e6, (0.4 * 0.0033 + 0.1 * 0.008) / 0.5),
        # Exactly the top of the highest bracket (80 %).
        (8e6, (0.4 * 0.0033 + 0.2 * 0.008 + 0.2 * 0.01) / 0.8),
    ],
)
def test_interest_rate_adds_weighted_bidrag(
    loan_amount: float, expected_bidrag: float
) -> None:
    loan = RealkreditLoan(loan_amount, HOME_PRICE, NOMINAL_RATE)
    assert loan.interest_rate_with_bidrag == pytest.approx(
        NOMINAL_RATE + expected_bidrag
    )


def test_init_principal_includes_kurstab_and_kursskaering() -> None:
    # Kurstab (2 %) + kursskæring (0.25 %) of the nominal loan amount.
    loan = RealkreditLoan(LOAN, HOME_PRICE, NOMINAL_RATE)
    assert loan.init_principal == pytest.approx(
        LOAN + 0.02 * LOAN + 0.0025 * LOAN
    )


def test_fees() -> None:
    # Reduced tinglysningsafgift + ekspeditionsgebyr + kurtage + kurssikring
    # + lawyer fees. Only the tinglysningsafgift (1825 DKK + 1.25 % of the
    # pant, Skattestyrelsen 2026) has a cited source; its 0.25 reduction
    # factor does not.
    expected = (
        0.25 * (1825 + 0.0125 * LOAN)
        + 9000
        + 0.0015 * LOAN
        + 0.005 * LOAN
        + 8000
    )
    assert RealkreditLoanFees(LOAN).tot_fees == pytest.approx(expected)
