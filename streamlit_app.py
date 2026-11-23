"""Web app for one home financing scenario.

Run from the repo root: `uv run streamlit run streamlit_app.py`.
Streamlit reruns this script from the top on every user interaction, so
the widget values below are always the current inputs.
"""

import streamlit as st
from pydantic import ValidationError

from dk_home_financing import Config, calc_results, plot
from dk_home_financing.fields import (
    FIELD_GROUPS,
    error_message,
    field_choices,
    field_type,
    is_fraction,
)

# Short widget labels; the field descriptions become the help tooltips.
_LABELS = {
    "home_price": "Home price (DKK)",
    "home_appreciation_rate": "Home appreciation (%/year)",
    "init_cash": "Initial cash (DKK)",
    "init_net_monthly_income": "Net monthly income (DKK)",
    "init_monthly_living_expenses": "Monthly living expenses (DKK)",
    "n_adults": "Adults",
    "loan_amount": "Loan amount (DKK)",
    "loan_interest_rate": "Loan interest rate (%/year)",
    "interest_only_years": "Interest-only years",
    "n_years": "Years",
    "financial_return_rate": "Investment return (%/year)",
    "wage_growth_rate": "Wage growth (%/year)",
    "inflation_rate": "Inflation (%/year)",
    "national_home_price_growth_rate": "National home price growth (%/year)",
    "equity_tax_cutoff_growth_rate": "Equity tax cutoff growth (%/year)",
}


def _field_input(name: str) -> object:
    """Show the field's sidebar widget and return its value for Config."""
    field = Config.model_fields[name]
    label = _LABELS[name]
    # The key names the widget, so tests can find it by field name.
    key, help_text = name, field.description
    choices = field_choices(name)
    if choices is not None:
        return st.sidebar.radio(
            label,
            choices,
            index=choices.index(field.default),
            horizontal=True,
            key=key,
            help=help_text,
        )
    if is_fraction(name):
        percent = st.sidebar.number_input(
            label,
            value=float(field.default) * 100,
            step=0.5,
            key=key,
            help=help_text,
        )
        return percent / 100
    if field_type(name) is int:
        return st.sidebar.number_input(
            label, value=int(field.default), step=1, key=key, help=help_text
        )
    return st.sidebar.number_input(
        label,
        value=float(field.default),
        step=1000.0,
        format="%.0f",
        key=key,
        help=help_text,
    )


def _dkk(amount: float) -> str:
    return f"{amount:,.0f} DKK"


st.title("Danish home financing")

values = {}
for group, names in FIELD_GROUPS.items():
    st.sidebar.subheader(group)
    for name in names:
        values[name] = _field_input(name)

try:
    cfg = Config.model_validate(values)
except ValidationError as e:
    for error in e.errors(include_url=False):
        loc = error["loc"]
        # A model validator has no location; its message names the fields.
        prefix = f"{_LABELS[str(loc[0])]}: " if loc else ""
        st.error(prefix + error_message(error))
    st.stop()

results = calc_results(cfg)
if results is None:
    st.error(
        "Not affordable: the cash does not cover the down payment and fees."
    )
    st.stop()


loan = results.realkredit_loan
# Two rows of three; st.columns stack on narrow screens.
row1 = st.columns(3)
row1[0].metric(
    f"Net worth after {cfg.n_years} years",
    _dkk(results.final_net_worth),
    help="Home value plus investments, minus the remaining loan",
)
row1[1].metric(
    "First monthly payment",
    _dkk(results.first_monthly_payment),
    help="Rises after an interest-only period",
)
row1[2].metric(
    "Initial investment",
    _dkk(results.init_investment),
    help="Cash left after the down payment and loan fees",
)
row2 = st.columns(3)
row2[0].metric(
    "Loan principal",
    _dkk(loan.init_principal),
    help=f"{loan.loan_to_value_ratio:.0%} of the price, kurstab and"
    " kursskæring included",
)
row2[1].metric("Down payment", _dkk(loan.down_payment))
row2[2].metric("Loan fees", _dkk(loan.fees))

if results.first_shortfall_month is not None:
    month = results.first_shortfall_month
    st.warning(
        f"The monthly funds go negative from month {month} (year"
        f" {(month - 1) // 12 + 1}); later values are rough."
    )

st.pyplot(plot(results))
