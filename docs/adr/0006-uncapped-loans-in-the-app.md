# 0006: Leave the app's loans uncapped by default

- Status: Accepted
- Date: 2026-12-03

## Context
The app's heatmap shows, for each home price and appreciation rate, the
final net worth at the best loan-to-value ratio. The household's loan
amount can limit those ratios, or the ratios can run to the 80 %
realkredit limit of each price.

## Decision
The sidebar's loan amount is the max loan amount: the most the household
can borrow. A box, unticked by default, caps every cell's loans at it.
Unticked, each cell's ratios run up to 80 % of its price.

## Consequences
By default, the heatmap compares prices without the household's
borrowing limit, and its cached cells do not depend on the max loan
amount. Ticking the box shows what the household can actually borrow.
