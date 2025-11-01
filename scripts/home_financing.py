from abc import ABC, abstractmethod
import sys

import numpy as np

import utils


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
    def __init__(self, loan_amount, home_price):
        self._nominal_loan_amount = loan_amount
        self._loan_to_value_ratio = loan_amount / home_price
        self._down_payment = home_price - self._nominal_loan_amount
        self._bidrag = self._calc_bidrag()
        self._kurstab = self._calc_kurstab()
        self._kursskaering = self._calc_kursskaering()
        self._expenses = self._calc_expenses()
        self._init_principal = self._calc_init_principal()
        self._fees = _RealkreditLoanFees(self._nominal_loan_amount).tot_fees
    
    def _calc_bidrag(self):
        if self._loan_to_value_ratio < 0.40:
            bidrag = 0.0033
        elif self._loan_to_value_ratio < 0.60:
            bidrag = 0.008
        else:
            bidrag = 0.01
        return bidrag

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
    def bidrag(self):
        return self._bidrag


class _PointSequence(ABC):
    @abstractmethod
    def _calc_values(self):
        pass

    @property
    def ts(self):
        return self._ts

    @property
    def values(self):
        return self._values


class _ContinuousSequence(_PointSequence):
    def __init__(self, n_years):
        self._ts = np.linspace(0.0, n_years, 1000)


class _MonthlySequence(_PointSequence):
    def __init__(self, n_years):
        self._ts = np.linspace(0.0, n_years, 12 * n_years + 1)


class _YearlySequence(_PointSequence):
    def __init__(self, n_years):
        self._ts = np.linspace(0.0, n_years, n_years + 1)


class _HomeValues(_YearlySequence):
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


class _BracketTaxes(_MonthlySequence):
    def __init__(self, cutoff_val, low_rate, high_rate, taxable_vals):
        self._cutoff_val = cutoff_val
        self._low_rate = low_rate
        self._high_rate = high_rate
        self._taxable_vals = taxable_vals
        self._values = self._calc_values()

    def _calc_values(self):
        low_bracket_values = np.minimum(self._taxable_vals, self._cutoff_val)
        high_bracket_values = np.maximum(
            self._taxable_vals - self._cutoff_val, 0.0
        )

        low_taxes = self._low_rate * low_bracket_values
        high_taxes = self._high_rate * high_bracket_values
        taxes = low_taxes + high_taxes
        return taxes


class _HomeTaxes(_MonthlySequence):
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

    @staticmethod
    def _yearly_to_monthly_taxes(yearly_taxes):
        monthly_taxes = (
            (1/12) * np.ones((12,1)) * yearly_taxes[:-1]
        )

        monthly_taxes = np.concatenate(
            [np.array([0.0]), monthly_taxes.flatten(order='F')]
        )
        return monthly_taxes

    def _calc_values(self):
        property_value_taxes = _BracketTaxes(
            cutoff_val=9_200_000,
            low_rate=utils.EJENDOMSVAERDISKAT_LOW,
            high_rate=utils.EJENDOMSVAERDISKAT_HIGH,
            taxable_vals=self._taxable_property_vals
        ).values
        land_value_taxes = utils.GRUNDSKYLD * self._taxable_land_vals

        yearly_taxes = property_value_taxes + land_value_taxes
        monthly_taxes = self._yearly_to_monthly_taxes(yearly_taxes)
        return monthly_taxes


class _AmortizedLoan(_MonthlySequence):
    def __init__(self, init_principal, bidrag, loan_interest_rate,
                 loan_duration):
        super().__init__(loan_duration)
        self._init_principal = init_principal
        self._bidrag = bidrag
        self._loan_interest_rate = loan_interest_rate
        self._loan_duration = loan_duration
        self._monthly_interest_rate = self._calc_monthly_interest_rate()
        self._total_months = loan_duration * 12
        self._monthly_payment = self._calc_monthly_payment()
        self._payment_schedule = self._calc_payment_schedule()
        self._values = self._calc_values()

    def _calc_eff_interest_rate(self):
        eff_interest_rate = self._loan_interest_rate + self._bidrag
        return eff_interest_rate

    def _calc_monthly_interest_rate(self):
        eff_interest_rate = self._calc_eff_interest_rate()
        monthly_interest_rate = eff_interest_rate / 12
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
        cumulative_vals = np.cumsum(self._payment_schedule['principal_values'])
        remaining_debt_vals = -np.flip(cumulative_vals)
        remaining_debt_vals[-1] = 0.0 # Flips from -0.0 to 0.0.
        return remaining_debt_vals


def _calc_cash_after_loan(init_cash, realkredit_loan):
    cash_after_loan = (
        init_cash - realkredit_loan.down_payment - realkredit_loan.fees
    )
    if cash_after_loan < 0.0:
        print(f'Init cash insufficient! ({cash_after_loan} DKK)')
        sys.exit()
    return cash_after_loan


class _MonthlyFunds(_MonthlySequence):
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
        deduction_vals = utils.CAPITAL_TAX_RATE_NEG * interest_vals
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


class _NetFinancialValues(_ContinuousSequence):
    def __init__(self, init_val, financial_return_rate, yearly_investments,
                 n_years):
        super().__init__(n_years)
        self._init_val = init_val
        self._financial_return_rate = financial_return_rate
        self._yearly_investments = yearly_investments
        self._gross_values = self._calc_gross_values()
        self._taxes = self._calc_taxes()
        self._values = self._calc_values()

    def _calc_gross_values(self):
        gross_returns = (
            (1 / self._financial_return_rate) * (
                (self._yearly_investments
                + self._init_val * self._financial_return_rate)
                * np.exp(self._financial_return_rate * self._ts)
                - self._yearly_investments
            )
        )
        return gross_returns
    
    def _calc_taxes(self):
        gross_returns = self._gross_values - (
            self._init_val + self._yearly_investments * self._ts
        )
        taxes = utils.EQUITY_TAX_RATE_HIGH * gross_returns
        return taxes

    def _calc_values(self):
        net_values = self._gross_values - self._taxes
        return net_values


class _TotalValues(_PointSequence):
    def __init__(self, point_sequences):
        self._point_sequences = point_sequences
        self._ts = self._calc_ts()
        self._values = self._calc_values()
    
    def _calc_ts(self):
        all_ts = np.array([])
        for point_sequence in self._point_sequences:
            all_ts = np.union1d(all_ts, point_sequence.ts)
        return all_ts

    @staticmethod
    def _set_neg_idx_vals_to_zero(inds, interpolated_values):
        neg_inds = inds < 0
        interpolated_values[neg_inds] = 0
        return interpolated_values

    def _calc_interpolated_values(self, points):
        inds = np.searchsorted(points.ts, self._ts, side='right') - 1
        interpolated_values = points.values[inds]
        interpolated_values = self._set_neg_idx_vals_to_zero(
            inds, interpolated_values
        )
        return interpolated_values

    def _fill_forward(self, all_interpolated_values):
        for i, points in enumerate(self._point_sequences):
            interpolated_values = self._calc_interpolated_values(points)
            all_interpolated_values[i] = interpolated_values
        return all_interpolated_values

    def _calc_all_interpolated_values(self):
        all_interpolated_values = np.zeros(
            (len(self._point_sequences), len(self._ts))
        )
        all_interpolated_values = self._fill_forward(all_interpolated_values)
        return all_interpolated_values

    def _calc_values(self):
        all_interpolated_values = self._calc_all_interpolated_values()
        total_values = all_interpolated_values.sum(axis=0)
        return total_values


def calc_output(params):
    home_values = _HomeValues(
        params['loan_duration'], params['home_price'],
        params['home_appreciation_rate']
    )
    home_taxes = _HomeTaxes(params['loan_duration'], home_values)

    realkredit_loan = _RealkreditLoan(
        params['loan_amount'], params['home_price']
    )
    amortized_loan = _AmortizedLoan(
        realkredit_loan.init_principal, realkredit_loan.bidrag,
        params['loan_interest_rate'], params['loan_duration']
    )

    cash_after_loan = _calc_cash_after_loan(
        params['init_cash'], realkredit_loan
    )

    monthly_funds = _MonthlyFunds(
        params['loan_duration'], params['init_net_monthly_income'],
        params['init_monthly_disposable_income'],
        amortized_loan.payment_schedule, cash_after_loan, home_taxes
    )

    init_investment = monthly_funds.values[0]
    yearly_investments = (
        monthly_funds.values[1:].sum() / params['loan_duration']
    )

    net_investment_returns = _NetFinancialValues(
        init_val=init_investment,
        financial_return_rate=params['financial_return_rate'],
        yearly_investments=yearly_investments,
        n_years=params['loan_duration']
    )

    point_sequences = [home_values, net_investment_returns, amortized_loan]
    total_values = _TotalValues(point_sequences)

    output = {
        'home_values': home_values,
        'realkredit_loan': realkredit_loan,
        'amortized_loan': amortized_loan,
        'monthly_funds': monthly_funds,
        'yearly_investments': yearly_investments,
        'net_investment_returns': net_investment_returns,
        'total_values': total_values
    }

    return output
