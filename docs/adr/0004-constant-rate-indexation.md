# 0004: Index amounts by one constant yearly rate each

- Status: Accepted
- Date: 2026-11-19

## Context
Income, expenses and tax limits grow over a 30-year horizon. Real
indexation follows several indices with their own rules (adjustment
intervals, lags, rounding), which would add detail with little effect on
the outcome compared with the uncertainty of the rates themselves.

## Decision
Each amount follows one index, with one constant effective annual rate
from `Config`, applied once a year (`indexation.index_amounts`). The
indices in use are listed in `docs/architecture.md` § Modeling
principles.

## Consequences
The assumptions are few and explicit, and varying the rates gives the
range of outcomes between best and worst cases. Real rules are added only
when they matter for that range.
