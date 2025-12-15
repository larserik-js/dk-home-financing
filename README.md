# Personal Economy
> Contains tools for making better investment decisions. 

Several tools are included, among others:
* _Rebalancing_, which gives the user information on the proper amounts to invest in different financial instruments, given a portfolio risk allocation.
* _Dividend dates_, which provides information on the next payout dates and amounts for given stocks.

## Setup (macOS & Linux)
Using ``uv`` for managing packages, everything can be set up simply by navigating to the project folder, and installing the necessary dependencies:
```sh
cd personal-economy
uv sync
```

## Usage
```sh
cd examples
uv run python rebalancing.py
```

## Meta
Lars Erik J. Skjegstad - lars_erik_skjegstad@hotmail.com

This repository exists for demonstration purposes only, and thus does not come with a license.
