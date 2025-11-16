import sys

import numpy as np

from src.utils import MonthlySequence, YearlySequence, TotalValues
from src import tax


class _RealkreditLoanFees:
    def __init__(self, nominal_loan_amount):
        self._nominal_loan_amount = nominal_loan_amount
        self._tinglysningsafgift = self._calc_tinglysningsafgift()
        self._ekspeditionsgebyr = 9000
        self._kurtage = self._calc_kurtage()
        self._kurssikring = self._calc_kurssikring()
        self._lawyer_fees = 8000
        self._tot_fees = self._calc_tot_fees()

    def _calc_tinglysningsafgift(self):
        fixed_fee = 1825 # Year 2023
        tinglysningsafgift = fixed_fee + 0.0145 * self._nominal_loan_amount
        reduced_tinglysningsafgift = 0.25 * tinglysningsafgift
        return reduced_tinglysningsafgift
    
    def _calc_kurtage(self):
        kurtage = 0.0015 * self._nominal_loan_amount
        return kurtage
    
    def _calc_kurssikring(self):
        kurssikring = 0.005 * self._nominal_loan_amount
        return kurssikring

    def _calc_tot_fees(self):
        if not np.isclose(self._nominal_loan_amount, 0.0):
            tot_fees = (
                self._tinglysningsafgift + self._ekspeditionsgebyr +
                self._kurtage + self._kurssikring + self._lawyer_fees
            )
        else:
            tot_fees = 0.0
        return tot_fees

    @property
    def tot_fees(self):
        return self._tot_fees


class _RealkreditLoan:
    def __init__(self, loan_amount, home_price, nominal_interest_rate):
        self._nominal_loan_amount = loan_amount
        self._loan_to_value_ratio = loan_amount / home_price
        self._down_payment = home_price - self._nominal_loan_amount
        self._bidrag = self._calc_bidrag()
        self._kurstab = self._calc_kurstab()
        self._kursskaering = self._calc_kursskaering()
        self._expenses = self._calc_expenses()
        self._init_principal = self._calc_init_principal()
        self._fees = _RealkreditLoanFees(self._nominal_loan_amount).tot_fees
        self._nominal_interest_rate = nominal_interest_rate
        self._eff_interest_rate = self._calc_eff_interest_rate()
    
    def _calc_bidrag(self):
        if self._loan_to_value_ratio < 0.40:
            bidrag = 0.0033
        elif self._loan_to_value_ratio < 0.60:
            bidrag = 0.008
        else:
            bidrag = 0.01
        return bidrag

    def _calc_eff_interest_rate(self):
        eff_interest_rate = self._nominal_interest_rate + self._bidrag
        return eff_interest_rate

    def _calc_kurstab(self):
        kurstab = 0.02 * self._nominal_loan_amount
        return kurstab
    
    def _calc_kursskaering(self):
        kursskaering = 0.0025 * self._nominal_loan_amount
        return kursskaering
    
    def _calc_expenses(self):
        expenses = self._kurstab + self._kursskaering
        return expenses
    
    def _calc_init_principal(self):
        return self._nominal_loan_amount + self._expenses

    @property
    def loan_to_value_ratio(self):
        return self._loan_to_value_ratio

    @property
    def down_payment(self):
        return self._down_payment

    @property
    def init_principal(self):
        return self._init_principal
    
    @property
    def fees(self):
        return self._fees
    
    @property
    def eff_interest_rate(self):
        return self._eff_interest_rate


class _AmortizedLoan(MonthlySequence):
    def __init__(self, init_principal, eff_interest_rate, loan_duration):
        super().__init__(loan_duration)
        self._init_principal = init_principal
        self._eff_interest_rate = eff_interest_rate
        self._loan_duration = loan_duration
        self._monthly_interest_rate = self._calc_monthly_interest_rate()
        self._total_months = loan_duration * 12
        self._monthly_payment = self._calc_monthly_payment()
        self._payment_schedule = self._calc_payment_schedule()
        self._values = self._calc_values()

    def _calc_monthly_interest_rate(self):
        monthly_interest_rate = self._eff_interest_rate / 12
        return monthly_interest_rate

    def _calc_monthly_payment(self):
        monthly_payment = self._init_principal * (
            (self._monthly_interest_rate *
             (1 + self._monthly_interest_rate)**self._total_months)
            / ((1 + self._monthly_interest_rate)** self._total_months - 1)
        )
        return monthly_payment

    def _calc_payment_schedule(self):
        principal_values = np.zeros_like(self._ts)
        interest_values = np.zeros_like(self._ts)

        remaining_principal = self._init_principal

        for month in range(self._total_months):
            interest = remaining_principal * self._monthly_interest_rate
            principal = self._monthly_payment - interest

            principal_values[month + 1] = principal
            interest_values[month + 1] = interest

            remaining_principal -= principal

        total_values = principal_values + interest_values
        payment_schedule = {
            'principal_values': principal_values,
            'interest_values': interest_values,
            'total_values': total_values
        }

        return payment_schedule

    @property
    def payment_schedule(self):
        return self._payment_schedule

    def _calc_values(self):
        principal_vals = self._payment_schedule['principal_values']
        remaining_debt_vals = principal_vals.cumsum() - principal_vals.sum()
        return remaining_debt_vals


def _calc_cash_after_loan(init_cash, realkredit_loan):
    cash_after_loan = (
        init_cash - realkredit_loan.down_payment - realkredit_loan.fees
    )
    if cash_after_loan < 0.0:
        print(f'Init cash insufficient! ({cash_after_loan} DKK)')
        sys.exit()
    return cash_after_loan


class _HomeValues(YearlySequence):
    def __init__(self, n_years, home_price, home_appreciation_rate):
        super().__init__(n_years)
        self._home_price = home_price
        self._home_appreciation_rate = home_appreciation_rate
        self._values = self._calc_values()

    def _calc_values(self):
        home_values = self._home_price * np.exp(
            self._home_appreciation_rate * self._ts
        )
        return home_values


class _HomeTaxes(MonthlySequence):
    def __init__(self, n_years, home_values):
        super().__init__(n_years)
        self._home_vals = home_values.values
        self._public_assessment_vals = self._get_public_assessment_vals()
        self._land_vals = self._get_land_vals()
        self._carefulness_rate = 0.8
        self._taxable_property_vals = self._calc_taxable_property_vals()
        self._taxable_land_vals = self._calc_taxable_ground_vals()
        self._values = self._calc_values()

    def _get_public_assessment_vals(self):
        # Crude estimate
        public_assessment_vals = 0.8 * self._home_vals
        return public_assessment_vals

    def _get_land_vals(self):
        # Crude estimate
        land_vals = 0.6 * self._public_assessment_vals
        return land_vals

    def _calc_taxable_property_vals(self):
        taxable_property_vals = (
            self._carefulness_rate * self._public_assessment_vals
        )
        return taxable_property_vals

    def _calc_taxable_ground_vals(self):
        taxable_ground_vals = self._carefulness_rate * self._land_vals
        return taxable_ground_vals

    def _calc_values(self):
        property_value_taxes = tax.calc_bracket_taxes(
            cutoff=9_200_000,
            low_rate=tax.EJENDOMSVAERDISKAT_LOW,
            high_rate=tax.EJENDOMSVAERDISKAT_HIGH,
            taxable_values=self._taxable_property_vals
        )
        land_value_taxes = tax.GRUNDSKYLD * self._taxable_land_vals
        yearly_taxes = property_value_taxes + land_value_taxes
        monthly_taxes = self._yearly_to_monthly(yearly_taxes)
        return monthly_taxes


class _MonthlyFunds(MonthlySequence):
    def __init__(self, loan_duration, init_net_income, init_disposable_income,
                 payment_schedule, cash_after_loan, home_taxes):
        super().__init__(loan_duration)
        self._loan_duration = loan_duration
        self._init_net_income = init_net_income
        self._init_disposable_income = init_disposable_income
        self._debt_service_capacity_vals = (
            self._calc_debt_service_capacity_vals()
        )
        self._payment_schedule = payment_schedule
        self._interest_deduction_vals = self._calc_interest_deduction_vals()
        self._cash_after_loan = cash_after_loan
        self._taxes = home_taxes.values
        self._values = self._calc_values()

    def _calc_debt_service_capacity_vals(self):
        init_val = self._init_net_income - self._init_disposable_income
        # Assumes linear increase
        debt_service_capacity_vals = (
             init_val + (init_val / 10) * self._ts
        )
        return debt_service_capacity_vals

    def _calc_interest_deduction_vals(self):
        interest_vals = self._payment_schedule['interest_values']
        deduction_vals = tax.CAPITAL_TAX_RATE_NEG * interest_vals
        return deduction_vals

    def _calc_values(self):
        residual_income_vals = (
            self._debt_service_capacity_vals + self._interest_deduction_vals -
            self._payment_schedule['total_values'] - self._taxes
        )
        residual_income_vals[0] += self._cash_after_loan
        if np.any(residual_income_vals < 0.0):
            print(f'Negative monthly residual income!')
            sys.exit()
        return residual_income_vals


class _NetFinancialValues(MonthlySequence):
    def __init__(self, n_years, financial_return_rate, monthly_funds):
        super().__init__(n_years)
        self._financial_return_rate = financial_return_rate
        self._monthly_funds = monthly_funds.values
        self._gross_returns = self._calc_gross_returns()
        self._taxes = self._calc_taxes()
        self._net_returns = self._calc_net_returns()
        self._values = self._calc_values()

    def _calc_gross_returns(self):
        gross_returns = np.zeros_like(self._monthly_funds)

        for i in range(len(self._monthly_funds) - 1):
            investment = self._monthly_funds[i]

            if i == 0:
                time_slice = self._ts
            else:
                time_slice = self._ts[:-i]
            returns = investment * (
                np.exp(self._financial_return_rate * time_slice) - 1
            )
            gross_returns[i:] += returns
        return gross_returns
    
    def _calc_taxes(self):
        yearly_gross_values = self._monthly_to_yearly(self._gross_returns)
        yearly_taxes = tax.calc_bracket_taxes(
            cutoff=tax.EQUITY_TAX_CUTOFF,
            low_rate=tax.EQUITY_TAX_RATE_LOW,
            high_rate=tax.EQUITY_TAX_RATE_HIGH,
            taxable_values=yearly_gross_values
        )
        monthly_taxes = self._yearly_to_monthly(yearly_taxes)
        return monthly_taxes

    def _calc_net_returns(self):
        net_returns = self._gross_returns - self._taxes
        return net_returns

    def _calc_values(self):
        accumulated_monthly_funds = np.cumsum(self._monthly_funds)
        values = accumulated_monthly_funds + self._net_returns
        return values


def calc_output(params):
    realkredit_loan = _RealkreditLoan(
        params['loan_amount'], params['home_price'], params['loan_interest_rate']
    )
    amortized_loan = _AmortizedLoan(
        realkredit_loan.init_principal, realkredit_loan.eff_interest_rate,
        params['loan_duration']
    )
    cash_after_loan = _calc_cash_after_loan(
        params['init_cash'], realkredit_loan
    )

    home_values = _HomeValues(
        params['loan_duration'], params['home_price'],
        params['home_appreciation_rate']
    )
    home_taxes = _HomeTaxes(params['loan_duration'], home_values)

    monthly_funds = _MonthlyFunds(
        params['loan_duration'], params['init_net_monthly_income'],
        params['init_monthly_disposable_income'],
        amortized_loan.payment_schedule, cash_after_loan, home_taxes
    )

    net_investment_values = _NetFinancialValues(
        params['loan_duration'], params['financial_return_rate'], monthly_funds
    )

    point_sequences = [home_values, net_investment_values, amortized_loan]
    total_values = TotalValues(point_sequences)

    output = {
        'home_values': home_values,
        'realkredit_loan': realkredit_loan,
        'amortized_loan': amortized_loan,
        'monthly_funds': monthly_funds,
        'net_investment_values': net_investment_values,
        'total_values': total_values
    }

    return output
