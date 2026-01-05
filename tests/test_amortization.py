import numpy as np

from personal_economy.amortization import AmortizedLoan


def test_total_values_add_to_principal_and_interest():
    amortized_loan = AmortizedLoan(
        init_principal=5e6, eff_interest_rate=0.04, loan_duration=30
    )
    sched = amortized_loan.payment_schedule
    total_values_add_to_principal_and_interest = (
        np.allclose(
            sched['total_values'],
            sched['principal_values'] + sched['interest_values']
        )
    )
    assert total_values_add_to_principal_and_interest
