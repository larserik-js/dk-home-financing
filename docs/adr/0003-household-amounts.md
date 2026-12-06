# 0003: Model household amounts, with the number of adults

- Status: Accepted
- Date: 2026-11-18

## Context
Income, expenses, the loan and the investments are those of a household,
but some tax limits are per person: the equity tax cutoff and the 50,000
DKK limit of the interest deduction's higher rate.

## Decision
All amounts are per household. `Config.n_adults` (1 or 2, default 2)
multiplies the per-person limits.

## Consequences
One scenario describes the whole household. With two adults, the model
assumes a married couple, or investments and loan split evenly; uneven
splits are not modeled.
