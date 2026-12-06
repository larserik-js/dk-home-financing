# 0001: Use effective annual rates, except for the loan rate

- Status: Accepted
- Date: 2026-11-18

## Context
Values grew continuously with `exp(r * t)`, so a configured 7 % gave about
7.25 % a year. Historical returns, such as the geometric yearly averages
from `scripts/real_estate_returns.py`, are effective annual rates, so they
would have been overstated. Mortgage rates, however, are quoted as nominal
annual rates.

## Decision
Every `Config` rate is an effective annual rate, except
`loan_interest_rate`, which is nominal and compounded monthly. Yearly
values grow with `(1 + r) ** t`; monthly values with the monthly rate
`(1 + r) ** (1 / 12) - 1`.

## Consequences
Inputs can be taken directly from historical averages and from quoted
loan rates. Each `Config` field description states its convention, since
the two kinds sit side by side.
