# PRD: Danish home financing app

Status: living document; it describes the app as it should be.

## Goal
A web app that answers one question for a household buying a home in
Denmark: **which home price and loan-to-value ratio leave us the highest
net worth after a number of years**, given our income, expenses, cash and
an assumed home appreciation?

The app must be easy to try, look polished, and be honest about its
assumptions.

## Users
- A household considering a home purchase in Denmark, comfortable with
  numbers but not with realkredit details.
- A visitor who opens a demo link and spends a few minutes in it.

## Requirements

### Inputs
- The sidebar holds the household's inputs, one per `Config` field and
  grouped as in the CLI, with rates in percent and every field's
  description as its help text, except the loan amount's (below). Invalid
  inputs give a message per field.
- The home price and appreciation rate are not sidebar inputs: the
  heatmap varies them.
- The loan amount is the most the household can borrow. A checkbox,
  unticked by default, caps the loans at it (ADR 0006). The loan
  amount's help text says so instead of showing the field's description,
  which is about a single scenario's loan. Any amount from 0 up is
  accepted, also one above 80 % of the prices shown.

### Overview: price × appreciation heatmap
- Ranges for home prices and appreciation rates, set with sliders.
- One cell per price and rate, colored by the final net worth at the
  cell's best loan-to-value ratio, which is the cell's text. Cells where
  no ratio is possible without a monthly shortfall stay blank.
- Cells are 0.5M DKK and 1 %/year apart, and the ratios run in steps of
  5 %: coarse enough to appear within about a second.
- The highest net worth for each appreciation rate is marked, and the
  overall best cell is stated as metrics (net worth, price, appreciation,
  ratio).
- Hovering a cell shows its values and status.

### Detail: one clicked cell
- Clicking a cell shows its scenario below the heatmap, at its best
  ratio; the choice survives changes to the inputs.
- A headline with the net worth after the simulated years, then the
  loan principal, down payment, loan fees and initial investment.
- Values over time: home value, investments, remaining loan and net
  worth, with the net worth standing out.
- Net worth per loan-to-value ratio, from 0 to 80 %, with the best
  ratio, ratios with a monthly shortfall, and impossible ratios (cash too
  low, above the max loan amount) told apart. Hovering a ratio shows its
  loan, down payment, first monthly payment, net worth and status.

### Empty states
- The ranges hold no cell: only a warning that states how far apart the
  cells are; no heatmap, hint or scenario.
- Every cell in the ranges is blank: a warning, and the heatmap without
  the best-cell metrics.
- No cell clicked yet, or the clicked cell is outside the ranges: a hint
  to click a cell, and no scenario. The clicked cell's scenario returns
  when the ranges include it again.
- A blank cell is clicked: one message that no ratio is possible without a
  shortfall, and only the net worth per loan-to-value ratio, with no best
  ratio marked.

### Quality
- The heatmap appears within about a second at the default ranges;
  cells already calculated are cached.
- The values in the app match the library and the `homefin` CLI for the
  same inputs.

## Non-goals
- Financial advice, or a full model of Danish tax and lending rules:
  the assumptions are simplified and stated (see `docs/adr/`).
- Bank loans above the 80 % realkredit limit.
- Saving or sharing scenarios, user accounts.

## Future
- A range of outcomes from best- and worst-case rates, instead of one
  value per scenario.
- A public demo link.

## Open questions
- What extra information the values-over-time chart shows (the monthly
  cash flow, the end of the interest-only period).
- Where the first monthly payment goes (dropped from the summary; perhaps
  a payments-over-time section).
- Summary extras: the net worth split into home, investments and
  remaining loan; the payment after the interest-only period.
- Whether Streamlit's usage statistics are turned off.
