# 0002: Withhold the equity tax monthly as gains accrue

- Status: Accepted
- Date: 2026-11-18

## Context
The tax on investment gains was subtracted from the final values after the
fact, so money that goes to tax kept earning returns. The model taxes
gains yearly, as for investments taxed on the mark-to-market principle
(lagerbeskatning): in two brackets, with the cutoff reset every year.

## Decision
`investments.NetFinancialValues` runs month by month: the value grows, the
tax on the year's gain so far is withheld as it accrues, and the month's
funds are added. Each year's total tax is the bracket tax on that year's
gain.

## Consequences
Taxed money stops compounding, and each year's tax matches the bracket
rules. Withholding monthly instead of paying once a year slightly
understates the values, by the returns on the tax until it is due.
Losses are refunded at the low rate; ring-fencing of losses is not
modeled.
