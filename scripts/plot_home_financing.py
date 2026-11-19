import argparse
import sys
from typing import Literal, get_origin

from dk_home_financing import home_financing
from dk_home_financing.home_financing import Config as Cfg
from dk_home_financing.output import OutputManager


def _arg_type(annotation: object) -> type[int] | type[float]:
    # Config fields are floats, ints, or Literals of ints (n_adults);
    # Pydantic checks the parsed values.
    if annotation is int or get_origin(annotation) is Literal:
        return int
    return float


def _params_from_cli() -> Cfg:
    parser = argparse.ArgumentParser()

    for name, field in Cfg.model_fields.items():
        # argparse %-formats help strings; escape the literal %.
        description = field.description or ""
        parser.add_argument(
            f"--{name}",
            type=_arg_type(field.annotation),
            default=field.default,
            help=description.replace("%", "%%"),
        )

    args = parser.parse_args()
    return Cfg(**vars(args))


def _print_info(cfg: Cfg, results: home_financing.Results) -> None:
    print(f"- Initial cash = {cfg.init_cash:.2f} DKK.")
    print(f"- Home price = {cfg.home_price:.2f} DKK.")

    init_principal = results.realkredit_loan.init_principal
    loan_to_value_ratio_pct = (
        results.realkredit_loan.loan_to_value_ratio * 100.0
    )
    realkredit_loan_fees = results.realkredit_loan.fees
    print(
        f"- Take a loan of {init_principal:.2f} DKK, "
        + f"corresponding to {loan_to_value_ratio_pct:.0f}% "
        + "of the price, kurstab and kursskæring included."
    )
    print(f"- Pay {realkredit_loan_fees:.2f} DKK in loan fees.")
    print(
        "- Buy the home with the borrowed money, "
        + f"and {results.realkredit_loan.down_payment:.2f} DKK "
        + "as down payment."
    )
    print(
        f"- Invest {results.monthly_funds.values[0]} DKK "
        + "(available cash after loan plus residual income)."
    )
    monthly_payment = results.amortized_loan.payment_schedule["total_values"][
        1
    ]
    print(
        f"- Each month, pay {monthly_payment:.2f} DKK " + "in loan payments "
        "(increases after interest-only period)!"
    )
    print("- Each month, invest the residual household income).")
    print(
        f"- Final net worth after {cfg.n_years} years: "
        + f"{results.total_values.values[-1]:.2f} DKK."
    )


def _main() -> None:
    cfg = _params_from_cli()

    results = home_financing.calc_results(cfg)
    if results is None:
        sys.exit(
            "Not affordable: the cash does not cover the down payment and "
            "fees."
        )

    _print_info(cfg, results)
    if results.first_shortfall_month is not None:
        print(
            "- Warning: the monthly funds go negative from month "
            f"{results.first_shortfall_month} (year "
            f"{(results.first_shortfall_month - 1) // 12 + 1}); later "
            "values are rough."
        )

    fig = home_financing.plot(results)

    output = OutputManager(base_dir="outputs")
    output_path = output.file_path("home_financing.pdf")
    fig.savefig(output_path)
    print(f"Saved plot to {output_path}.")


if __name__ == "__main__":
    _main()
