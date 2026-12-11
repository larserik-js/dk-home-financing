import numpy as np
import pytest

from dk_home_financing import scenario, tax
from dk_home_financing.config import Config
from dk_home_financing.home import HomeTaxes, HomeValues
from dk_home_financing.realkredit import RealkreditLoan
from dk_home_financing.scenario import Results, calc_results

# Defaults: home price 10M, loan 5M (loan-to-value ratio 0.5), initial
# cash 5.1M, net income 50,000 and living expenses 20,000 a month, 30
# years, 2 adults.


def _results(cfg: Config) -> Results:
    results = calc_results(cfg)
    assert results is not None
    return results


@pytest.fixture
def results() -> Results:
    return _results(Config())


# --- Time points --------------------------------------------------------------


@pytest.mark.parametrize("n_years", [1, 3])
def test_monthly_sequences_have_twelve_points_per_year_plus_the_start(
    n_years: int,
) -> None:
    # Results: monthly sequences have 12 * n_years + 1 values.
    results = _results(Config(n_years=n_years))
    n_months = 12 * n_years + 1
    assert len(results.monthly_funds.values) == n_months
    assert len(results.net_investment_values.values) == n_months
    assert len(results.amortized_loan.values) == n_months


@pytest.mark.parametrize("n_years", [1, 3])
def test_home_values_have_one_point_per_year_plus_the_start(
    n_years: int,
) -> None:
    # Results: yearly sequences have n_years + 1 values.
    results = _results(Config(n_years=n_years))
    assert len(results.home_values.values) == n_years + 1


def test_net_worth_is_on_the_monthly_points_from_the_start_to_the_end() -> (
    None
):
    # TotalValues is on the union of its sequences' points: the yearly
    # points of the home are among the monthly ones, 0 to n_years.
    results = _results(Config(n_years=3))
    np.testing.assert_allclose(results.total_values.ts, np.arange(37) / 12)


# --- Feasibility: the down payment and fees ---------------------------------


def test_no_results_when_cash_does_not_cover_down_payment_and_fees() -> None:
    # Down payment 10M - 5M = 5M, plus fees, is more than 5M of cash.
    assert calc_results(Config(init_cash=5e6)) is None


def test_cash_exactly_covering_a_loan_free_purchase_gives_results() -> None:
    # A zero loan has no fees (realkredit), so the price is all it costs.
    results = _results(Config(home_price=4e6, loan_amount=0.0, init_cash=4e6))
    assert results.init_investment == pytest.approx(0.0, abs=1e-9)


def test_one_krone_short_of_a_loan_free_purchase_gives_no_results() -> None:
    cfg = Config(home_price=4e6, loan_amount=0.0, init_cash=4e6 - 1.0)
    assert calc_results(cfg) is None


@pytest.mark.parametrize(
    ("extra_cash", "feasible"), [(-1.0, False), (1.0, True)]
)
def test_cash_around_down_payment_plus_fees_decides_feasibility(
    extra_cash: float, feasible: bool
) -> None:
    # The fees come from realkredit's result for the default loan.
    fees = RealkreditLoan(5e6, 1e7, 0.04).fees
    cfg = Config(init_cash=5e6 + fees + extra_cash)
    assert (calc_results(cfg) is not None) == feasible


# --- The cash at the start --------------------------------------------------


def test_init_investment_is_the_cash_left_after_down_payment_and_fees(
    results: Results,
) -> None:
    # 5.1M of cash - (10M - 5M) of down payment - the loan's fees.
    expected = 5_100_000 - 5e6 - results.realkredit_loan.fees
    assert results.init_investment == pytest.approx(expected)
    assert results.monthly_funds.values[0] == pytest.approx(expected)


def test_a_loan_free_purchase_invests_the_cash_left_after_the_price() -> None:
    # 12M - 10M; a zero loan has no fees.
    results = _results(Config(loan_amount=0.0, init_cash=1.2e7))
    assert results.init_investment == pytest.approx(2e6)


def test_the_cash_left_at_the_start_is_invested_at_the_start(
    results: Results,
) -> None:
    assert results.net_investment_values.values[0] == pytest.approx(
        results.init_investment
    )


# --- The loan ---------------------------------------------------------------


def test_amortized_loan_repays_the_init_principal(
    results: Results,
) -> None:
    # The loan's principal includes kurstab and kursskæring (realkredit).
    sched = results.amortized_loan.payment_schedule
    assert sched["principal_values"].sum() == pytest.approx(
        results.realkredit_loan.init_principal
    )


def test_amortized_loan_uses_interest_rate_with_bidrag(
    results: Results,
) -> None:
    # Realkredit: bidrag is added to the interest rate. The first month's
    # interest is the monthly rate (ADR 0001: nominal / 12) on the
    # principal.
    first_interest = results.amortized_loan.payment_schedule[
        "interest_values"
    ][1]
    expected = (
        results.realkredit_loan.init_principal
        * results.realkredit_loan.interest_rate_with_bidrag
        / 12
    )
    assert first_interest == pytest.approx(expected)


def test_interest_only_years_delay_repayment() -> None:
    results = _results(Config(interest_only_years=5))
    principal = results.amortized_loan.payment_schedule["principal_values"]
    np.testing.assert_allclose(principal[: 5 * 12 + 1], 0.0)
    assert np.all(principal[5 * 12 + 1 :] > 0.0)


def test_loan_is_fully_repaid_at_the_end(results: Results) -> None:
    # Config.n_years: the loan duration equals the years simulated.
    assert results.amortized_loan.values[0] < 0.0
    assert results.amortized_loan.values[-1] == pytest.approx(0.0, abs=1e-3)


def test_first_monthly_payment_is_the_annuity_payment(
    results: Results,
) -> None:
    # Annuity over 360 months at the monthly rate r = rate with bidrag /
    # 12: P * r / (1 - (1 + r) ** -360).
    principal = results.realkredit_loan.init_principal
    r = results.realkredit_loan.interest_rate_with_bidrag / 12
    expected = principal * r / (1 - (1 + r) ** -360)
    assert results.first_monthly_payment == pytest.approx(expected)


def test_first_monthly_payment_is_interest_only_then_rises() -> None:
    results = _results(Config(interest_only_years=5))
    loan = results.realkredit_loan
    expected = loan.init_principal * loan.interest_rate_with_bidrag / 12
    assert results.first_monthly_payment == pytest.approx(expected)
    # Month 61 is the first month of repayment.
    payments = results.amortized_loan.payment_schedule["total_values"]
    assert payments[61] > results.first_monthly_payment


# --- The home ---------------------------------------------------------------


def test_home_values_grow_from_the_price_at_the_appreciation_rate() -> None:
    # 10M * 1.05 ** k at the end of year k.
    results = _results(Config(n_years=3, home_appreciation_rate=0.05))
    np.testing.assert_allclose(
        results.home_values.values, 1e7 * 1.05 ** np.arange(4)
    )


# --- Monthly funds ----------------------------------------------------------


def test_without_a_loan_the_funds_are_income_minus_expenses_and_taxes() -> (
    None
):
    # No loan: no payments and no interest deduction. The home taxes are
    # home's result for the same home and rates.
    cfg = Config(
        n_years=2,
        loan_amount=0.0,
        init_cash=1.2e7,
        wage_growth_rate=0.0,
        inflation_rate=0.0,
    )
    results = _results(cfg)
    home_taxes = HomeTaxes(
        2,
        HomeValues(2, 1e7, cfg.home_appreciation_rate),
        cfg.national_home_price_growth_rate,
    )
    # 50,000 - 20,000 = 30,000 a month before home taxes.
    np.testing.assert_allclose(
        results.monthly_funds.values[1:], 30_000 - home_taxes.values[1:]
    )


def test_wage_growth_raises_income_from_the_second_year() -> None:
    without_growth = _results(Config(wage_growth_rate=0.0))
    with_growth = _results(Config(wage_growth_rate=0.03))
    funds_diff = (
        with_growth.monthly_funds.values - without_growth.monthly_funds.values
    )
    # Default net income is 50,000 a month: 50,000 * 0.03 = 1,500 more in
    # each month of year 2.
    np.testing.assert_allclose(funds_diff[:13], 0.0, atol=1e-6)
    np.testing.assert_allclose(funds_diff[13:25], 1_500)


def test_inflation_raises_living_expenses_from_the_second_year() -> None:
    without_inflation = _results(Config(inflation_rate=0.0))
    with_inflation = _results(Config(inflation_rate=0.02))
    funds_diff = (
        without_inflation.monthly_funds.values
        - with_inflation.monthly_funds.values
    )
    # Default living expenses are 20,000 a month: 20,000 * 0.02 = 400 more
    # in each month of year 2.
    np.testing.assert_allclose(funds_diff[:13], 0.0, atol=1e-6)
    np.testing.assert_allclose(funds_diff[13:25], 400)


def test_two_adults_double_the_interest_deduction_limit() -> None:
    # ADR 0003: the 50,000 limit is per adult. Over one year with more
    # than 100,000 of interest, the second adult's 50,000 is deducted at
    # the higher rate instead of the lower: 50,000 * 0.08 = 4,000 more.
    one_adult = _results(Config(n_years=1, n_adults=1))
    two_adults = _results(Config(n_years=1, n_adults=2))
    interest = one_adult.amortized_loan.payment_schedule["interest_values"]
    assert interest.sum() > 2 * tax.INTEREST_DEDUCTION_CUTOFF
    extra = tax.INTEREST_DEDUCTION_CUTOFF * (
        tax.INTEREST_DEDUCTION_RATE_BELOW_CUTOFF
        - tax.INTEREST_DEDUCTION_RATE_ABOVE_CUTOFF
    )
    funds_diff = (
        two_adults.monthly_funds.values - one_adult.monthly_funds.values
    )
    assert funds_diff.sum() == pytest.approx(extra)


def test_national_home_prices_reach_the_home_taxes() -> None:
    # The ejendomsværdiskat cutoff follows national home prices. The
    # taxable value, 0.64 * 10M = 6.4M, grows 7 % a year and passes the
    # cutoff (9,007,000 in 2026) within 30 years, so a faster growing
    # cutoff leaves less of it at the high rate and more funds.
    slow = _results(Config(national_home_price_growth_rate=0.0))
    fast = _results(Config(national_home_price_growth_rate=0.05))
    np.testing.assert_allclose(
        fast.home_values.values, slow.home_values.values
    )
    assert fast.monthly_funds.values.sum() > slow.monthly_funds.values.sum()


# --- Shortfalls -------------------------------------------------------------


def test_shortfall_from_the_first_month_when_income_is_too_low() -> None:
    # 25,000 - 20,000 = 5,000 a month after living expenses cannot cover
    # the loan payment.
    results = _results(Config(init_net_monthly_income=25_000))
    assert results.first_shortfall_month == 1


def test_shortfall_starts_when_repayment_starts() -> None:
    # Constant income, expenses and home taxes. Rough monthly amounts:
    # interest only 5.11M * 0.0442 / 12 = 18,800, then an annuity of
    # about 28,200; home taxes about 4,400; deduction about 5,100.
    # 42,000 - 20,000 - 18,800 - 4,400 + 5,100 = +3,900 during the 5
    # interest-only years, about -5,500 once the annuity starts.
    cfg = Config(
        init_net_monthly_income=42_000,
        interest_only_years=5,
        wage_growth_rate=0.0,
        inflation_rate=0.0,
        home_appreciation_rate=0.0,
        national_home_price_growth_rate=0.0,
    )
    results = _results(cfg)
    # Months 1-60 are interest only; month 61 is the first repayment.
    assert results.first_shortfall_month == 61


def test_no_shortfall_when_funds_stay_positive() -> None:
    results = _results(Config(init_net_monthly_income=100_000))
    assert results.first_shortfall_month is None


def test_a_shortfall_does_not_stop_the_calculation() -> None:
    results = _results(Config(n_years=2, init_net_monthly_income=25_000))
    assert results.first_shortfall_month is not None
    assert len(results.total_values.values) == 25
    assert np.all(np.isfinite(results.total_values.values))


def test_a_shortfall_is_subtracted_from_the_investments() -> None:
    # Results.first_shortfall_month: shortfalls are subtracted as they
    # are. With a 0 % return there are no gains and no equity tax, so the
    # investments are the running sum of the monthly funds. Not yet a
    # modeled withdrawal (recorded); the investments may go negative.
    cfg = Config(init_net_monthly_income=25_000, financial_return_rate=0.0)
    results = _results(cfg)
    assert results.first_shortfall_month == 1
    np.testing.assert_allclose(
        results.net_investment_values.values,
        np.cumsum(results.monthly_funds.values),
    )


def test_first_shortfall_month_is_the_first_negative_month() -> None:
    monthly_funds = np.array([100.0, 5.0, -1.0, 3.0, -2.0])
    assert scenario.first_shortfall_month(monthly_funds) == 2


def test_a_month_of_zero_funds_is_not_a_shortfall() -> None:
    monthly_funds = np.array([100.0, 0.0, 0.0])
    assert scenario.first_shortfall_month(monthly_funds) is None


def test_a_negative_start_is_a_shortfall_at_index_0() -> None:
    monthly_funds = np.array([-1.0, 5.0])
    assert scenario.first_shortfall_month(monthly_funds) == 0


# --- Investments ------------------------------------------------------------


def test_the_monthly_funds_are_invested_each_month() -> None:
    # With a 0 % return (no gains, no equity tax), each month's value is
    # the last plus that month's funds.
    results = _results(Config(financial_return_rate=0.0))
    assert results.first_shortfall_month is None
    np.testing.assert_allclose(
        results.net_investment_values.values,
        np.cumsum(results.monthly_funds.values),
    )


def test_two_adults_double_the_equity_tax_cutoff() -> None:
    # ADR 0003: the cutoff is per adult. Without a loan there is no
    # interest deduction, so the funds are the same; 5M invested at 7 %
    # gains about 350,000 a year, above the cutoff of 79,400 for one
    # adult, so two adults pay less tax and end with more.
    one_adult = _results(Config(loan_amount=0.0, init_cash=1.5e7, n_adults=1))
    two_adults = _results(Config(loan_amount=0.0, init_cash=1.5e7, n_adults=2))
    np.testing.assert_allclose(
        two_adults.monthly_funds.values, one_adult.monthly_funds.values
    )
    assert (
        two_adults.net_investment_values.values[-1]
        > one_adult.net_investment_values.values[-1]
    )


def test_a_faster_growing_equity_tax_cutoff_leaves_more_investments() -> None:
    # The default investments gain far more than the cutoff each year;
    # a higher cutoff puts less of the gain at the high rate.
    slow = _results(Config(equity_tax_cutoff_growth_rate=0.0))
    fast = _results(Config(equity_tax_cutoff_growth_rate=0.05))
    np.testing.assert_allclose(
        fast.monthly_funds.values, slow.monthly_funds.values
    )
    assert (
        fast.net_investment_values.values[-1]
        > slow.net_investment_values.values[-1]
    )


# --- Net worth --------------------------------------------------------------


def test_net_worth_is_home_plus_investments_minus_remaining_loan() -> None:
    # The loan's values are the remaining debt as negative numbers; the
    # home's value of year k holds through months 12k to 12k + 11.
    results = _results(Config(n_years=3))
    months = np.arange(37)
    expected = (
        results.home_values.values[months // 12]
        + results.net_investment_values.values
        + results.amortized_loan.values
    )
    np.testing.assert_allclose(results.total_values.values, expected)


def test_final_net_worth_is_the_last_net_worth(results: Results) -> None:
    assert results.final_net_worth == pytest.approx(
        results.total_values.values[-1]
    )


def test_final_net_worth_is_final_home_value_plus_all_funds() -> None:
    # The loan is repaid at the end, and with a 0 % return the
    # investments are the sum of all monthly funds. Home: 10M * 1.07 ** 30.
    results = _results(Config(financial_return_rate=0.0))
    expected = 1e7 * 1.07**30 + results.monthly_funds.values.sum()
    assert results.final_net_worth == pytest.approx(expected)


@pytest.mark.xfail(
    strict=True,
    reason="scenario module docstring: the net worth is the home value plus"
    " the investments minus the remaining loan, so a zero loan has no"
    " payments at any rate; at a 0 % rate the values are NaN (recorded)",
)
def test_a_zero_loan_gives_the_same_results_at_any_loan_rate() -> None:
    cfg = Config(n_years=2, loan_amount=0.0, init_cash=1.2e7)
    at_zero = _results(cfg.model_copy(update={"loan_interest_rate": 0.0}))
    at_four = _results(cfg.model_copy(update={"loan_interest_rate": 0.04}))
    np.testing.assert_allclose(
        at_zero.total_values.values, at_four.total_values.values
    )
