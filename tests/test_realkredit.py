import pytest

from dk_home_financing.realkredit import RealkreditLoan

# Home price 10M and loan 5M (the Config defaults): loan-to-value 0.5.
HOME_PRICE = 1e7
LOAN = 5e6


@pytest.fixture
def loan() -> RealkreditLoan:
    return RealkreditLoan(LOAN, HOME_PRICE, nominal_interest_rate=0.04)


def test_loan_to_value_ratio_and_down_payment(loan: RealkreditLoan) -> None:
    assert loan.loan_to_value_ratio == pytest.approx(0.5)
    assert loan.down_payment == pytest.approx(5e6)


def test_init_principal_includes_kurstab_and_kursskaering(
    loan: RealkreditLoan,
) -> None:
    # Kurstab (2 %) + kursskæring (0.25 %) of the nominal loan amount.
    assert loan.init_principal == pytest.approx(
        LOAN + 0.02 * LOAN + 0.0025 * LOAN
    )


def test_fees(loan: RealkreditLoan) -> None:
    # Reduced tinglysningsafgift + ekspeditionsgebyr + kurtage + kurssikring
    # + lawyer fees.
    expected = (
        0.25 * (1825 + 0.0125 * LOAN)
        + 9000
        + 0.0015 * LOAN
        + 0.005 * LOAN
        + 8000
    )
    assert loan.fees == pytest.approx(expected)


def test_a_zero_loan_has_no_fees_and_no_bidrag() -> None:
    loan = RealkreditLoan(0.0, HOME_PRICE, nominal_interest_rate=0.04)
    assert loan.fees == pytest.approx(0.0)
    assert loan.interest_rate_with_bidrag == pytest.approx(0.04)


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
    loan = RealkreditLoan(loan_amount, HOME_PRICE, nominal_interest_rate=0.04)
    assert loan.interest_rate_with_bidrag == pytest.approx(
        0.04 + expected_bidrag
    )
