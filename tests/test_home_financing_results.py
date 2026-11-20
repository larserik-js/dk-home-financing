import pytest

from dk_home_financing.config import Config
from dk_home_financing.home_financing import Results, calc_results


@pytest.fixture
def results() -> Results:
    results = calc_results(Config(interest_only_years=0))
    assert results is not None
    return results


def test_init_investment_is_the_funds_at_the_start(results: Results) -> None:
    assert results.init_investment == pytest.approx(
        results.monthly_funds.values[0]
    )
    assert results.init_investment > 0.0


def test_first_monthly_payment_skips_the_initial_index(
    results: Results,
) -> None:
    payments = results.amortized_loan.payment_schedule["total_values"]
    assert payments[0] == pytest.approx(0.0)
    assert results.first_monthly_payment == pytest.approx(payments[1])
    assert results.first_monthly_payment > 0.0


def test_final_net_worth_is_the_last_total_value(results: Results) -> None:
    assert results.final_net_worth == pytest.approx(
        results.total_values.values[-1]
    )
