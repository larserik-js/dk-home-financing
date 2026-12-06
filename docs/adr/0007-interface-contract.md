# 0007: Keep the interface contract in the code

- Status: Accepted
- Date: 2026-12-06

## Context
The project has no network API, so there is no OpenAPI or similar
contract file. Its interfaces are the Python API, the inputs and the
`homefin` CLI. A generated contract, such as `Config`'s JSON schema,
would repeat what the code already states.

## Decision
The contract is the public API exported from `__init__.py` and its
docstrings, the `Config` field descriptions (with their units and
limits), and `homefin --help`, which is generated from them. No separate
contract file is kept.

## Consequences
The contract cannot drift from the code. A contract file is reconsidered
if a network API is added.
