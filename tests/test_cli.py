import re
import sys
from pathlib import Path

import pytest

from dk_home_financing import cli
from dk_home_financing.config import Config
from dk_home_financing.scenario import calc_results


@pytest.fixture(autouse=True)
def in_tmp_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    # The CLI saves home_financing.pdf in the current folder by default;
    # keep it out of the repo.
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _help_text(capsys: pytest.CaptureFixture[str]) -> str:
    with pytest.raises(SystemExit) as exc_info:
        cli.main(["--help"])
    assert exc_info.value.code == 0
    return capsys.readouterr().out


def _exit_code_and_err(
    argv: list[str], capsys: pytest.CaptureFixture[str]
) -> tuple[object, str]:
    with pytest.raises(SystemExit) as exc_info:
        cli.main(argv)
    return exc_info.value.code, capsys.readouterr().err


# --- Options ----------------------------------------------------------------


def test_options_not_given_keep_the_config_defaults() -> None:
    cfg, _ = cli.params_from_cli([])
    assert cfg == Config()


def test_dashed_options_set_the_config_fields() -> None:
    cfg, _ = cli.params_from_cli(["--cash", "123", "--adults", "1"])
    assert cfg.init_cash == pytest.approx(123.0)
    assert cfg.n_adults == 1


def test_short_flags_set_the_common_parameters(tmp_path: Path) -> None:
    # README: -p (home price), -l (loan amount), -a (appreciation rate,
    # in percent) and -o (output folder).
    cfg, output_dir = cli.params_from_cli(
        ["-p", "6e6", "-l", "4.8e6", "-a", "5", "-o", str(tmp_path)]
    )
    assert cfg.home_price == pytest.approx(6e6)
    assert cfg.loan_amount == pytest.approx(4.8e6)
    assert cfg.home_appreciation_rate == pytest.approx(0.05)
    assert output_dir == tmp_path


def test_rates_are_entered_in_percent() -> None:
    # README: "Rates are given in percent"; Config holds fractions.
    cfg, _ = cli.params_from_cli(["--inflation", "2", "--loan-rate", "4.5"])
    assert cfg.inflation_rate == pytest.approx(0.02)
    assert cfg.loan_interest_rate == pytest.approx(0.045)


# --- Help -------------------------------------------------------------------


def test_help_lists_the_config_fields(
    capsys: pytest.CaptureFixture[str],
) -> None:
    out = _help_text(capsys)
    assert out.startswith("usage: homefin")
    assert "-p PRICE, --price PRICE" in out
    assert "--wage-growth PCT" in out
    assert "--wage_growth_rate" not in out
    assert "--adults {1,2}" in out


def test_help_shows_every_config_field_description(
    capsys: pytest.CaptureFixture[str],
) -> None:
    # ADR 0007: --help is generated from the Config field descriptions.
    # argparse wraps lines, also after hyphens; compare without whitespace.
    out = "".join(_help_text(capsys).split())
    for name, field in Config.model_fields.items():
        description = "".join((field.description or "").split())
        assert f"{description}(default:" in out, name


def test_help_shows_the_options_under_group_headings(
    capsys: pytest.CaptureFixture[str],
) -> None:
    out = _help_text(capsys)
    headings = ["Home:", "Household:", "Loan:", "Growth assumptions:"]
    positions = [out.index(f"\n{heading}\n") for heading in headings]
    assert positions == sorted(positions)
    home_section = out[positions[0] : positions[1]]
    growth_section = out[positions[3] :]
    assert "--price" in home_section
    assert "--return" in growth_section
    assert "--price" not in growth_section


def test_help_shows_every_default(
    capsys: pytest.CaptureFixture[str],
) -> None:
    # argparse wraps the help texts; compare without line breaks.
    out = " ".join(_help_text(capsys).split())
    # One default per Config field, plus the output folder's.
    assert out.count("(default: ") == len(Config.model_fields) + 1
    assert "The home price (default: 10000000)" in out
    assert "(default: 2)" in out
    assert "(default: 7%)" in out


def test_help_shows_rates_in_percent(
    capsys: pytest.CaptureFixture[str],
) -> None:
    out = " ".join(_help_text(capsys).split())
    assert "--inflation PCT" in out
    # inflation_rate defaults to 0.02, shown as 2%.
    assert "(default: 2%)" in out
    assert "0.02" not in out


# --- Invalid options (exit code 2) ------------------------------------------


def test_n_adults_rejects_values_outside_its_choices(
    capsys: pytest.CaptureFixture[str],
) -> None:
    # The wording of argparse's choice error differs between Python
    # patch releases; check the exit code and the option only.
    code, err = _exit_code_and_err(["--adults", "3"], capsys)
    assert code == 2
    assert "--adults" in err


def test_non_numeric_value_exits_with_code_2(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code, err = _exit_code_and_err(["-p", "a lot"], capsys)
    assert code == 2
    assert "-p/--price" in err


def test_invalid_values_exit_with_a_message_per_option(
    capsys: pytest.CaptureFixture[str],
) -> None:
    # README: "Invalid values are reported per option, with exit code 2".
    code, err = _exit_code_and_err(["-p", "0", "--cash", "-1"], capsys)
    assert code == 2
    assert "argument -p/--price: Input should be greater than 0" in err
    assert "argument --cash: Input should be greater than or equal to 0" in err
    assert "Traceback" not in err


def test_inconsistent_values_exit_with_the_validator_message(
    capsys: pytest.CaptureFixture[str],
) -> None:
    # Config: the interest-only period must be shorter than n_years.
    code, err = _exit_code_and_err(
        ["--years", "10", "--interest-only", "10"], capsys
    )
    assert code == 2
    assert (
        "the interest-only period must be shorter than the years simulated"
        in err
    )


def test_a_loan_above_the_realkredit_limit_exits_with_the_largest_loan(
    capsys: pytest.CaptureFixture[str],
) -> None:
    # The default 5M loan is 83 % of 6M; the limit is 0.8 * 6M = 4.8M.
    code, err = _exit_code_and_err(["-p", "6000000"], capsys)
    assert code == 2
    assert "80%" in err
    assert "4,800,000 DKK" in err
    assert "Traceback" not in err


def test_rate_limits_are_reported_in_percent(
    capsys: pytest.CaptureFixture[str],
) -> None:
    # Growth rates: gt=-1 (-100%); loan rate: ge=0 (0%).
    code, err = _exit_code_and_err(
        ["--inflation", "-100", "--loan-rate", "-1"], capsys
    )
    assert code == 2
    assert "argument --inflation: Input should be greater than -100%" in err
    assert (
        "argument --loan-rate: Input should be greater than or equal to 0%"
        in err
    )


# --- Running a scenario -----------------------------------------------------


def test_main_reads_the_command_line_by_default(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # main: "argv defaults to the command line". No cash: not affordable.
    monkeypatch.setattr(sys, "argv", ["homefin", "--cash", "0"])
    assert cli.main() == 1


def test_unaffordable_scenario_only_prints_the_reason_to_stderr(
    in_tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # No cash cannot cover the default down payment of 1e7 - 5e6 DKK.
    assert cli.main(["--cash", "0"]) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert len(err.splitlines()) == 1
    assert "Not affordable" in err
    assert "cash does not cover the down payment and fees" in err
    assert not (in_tmp_path / "home_financing.pdf").exists()


def test_summary_states_the_inputs_and_the_down_payment(
    capsys: pytest.CaptureFixture[str],
) -> None:
    # The README example. Down payment = price - loan
    # = 6,000,000 - 4,800,000 = 1,200,000 DKK; loan-to-value ratio
    # = 4.8M / 6M = 80%; n_years defaults to 30.
    argv = ["-p", "6000000", "-l", "4800000", "--cash", "1500000"]
    assert cli.main(argv) == 0
    lines = capsys.readouterr().out.splitlines()
    assert "- Initial cash = 1500000.00 DKK." in lines
    assert "- Home price = 6000000.00 DKK." in lines
    assert (
        "- Buy the home with the borrowed money, and 1200000.00 DKK as"
        " down payment." in lines
    )
    assert any("corresponding to 80% of the price" in line for line in lines)
    assert any(
        line.startswith("- Final net worth after 30 years: ") for line in lines
    )


def test_summary_states_the_key_figures_with_two_decimals(
    capsys: pytest.CaptureFixture[str],
) -> None:
    # main prints the scenario's key figures (Results), in DKK with two
    # decimals, as in the README. Cash with three decimals.
    assert cli.main(["--cash", "5100000.123"]) == 0
    lines = capsys.readouterr().out.splitlines()
    results = calc_results(Config(init_cash=5_100_000.123))
    assert results is not None
    loan = results.realkredit_loan
    assert any(
        line.startswith(f"- Take a loan of {loan.init_principal:.2f} DKK,")
        for line in lines
    )
    assert f"- Pay {loan.fees:.2f} DKK in loan fees." in lines
    assert any(
        line.startswith(f"- Invest {results.init_investment:.2f} DKK ")
        for line in lines
    )
    assert any(
        line.startswith(
            f"- Each month, pay {results.first_monthly_payment:.2f} DKK "
        )
        for line in lines
    )
    assert "- Each month, invest the residual household income." in lines
    assert (
        f"- Final net worth after 30 years: {results.final_net_worth:.2f}"
        " DKK." in lines
    )


# Interest only in year 1 (months 1-12), repayment from month 13. With no
# growth, the rough monthly funds in DKK are, before and after:
# 42,000 income - 20,000 expenses - 18,800 interest - 4,400 home taxes
# + 5,100 deduction = +3,900, and with an annuity of about 26,100 instead
# of the interest -3,400.
_SHORTFALL_FROM_MONTH_13 = (
    "--income 42000 --interest-only 1 --wage-growth 0 --inflation 0"
    " --appreciation 0 --national-price-growth 0"
).split()


@pytest.mark.parametrize(
    ("argv", "month", "year"),
    [
        # No income: negative from the first month.
        pytest.param(["--income", "0"], 1, 1, id="month 1 is in year 1"),
        pytest.param(
            _SHORTFALL_FROM_MONTH_13, 13, 2, id="month 13 is in year 2"
        ),
    ],
)
def test_key_figures_end_with_a_warning_naming_the_first_shortfall(
    argv: list[str],
    month: int,
    year: int,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert cli.main(argv) == 0
    # The last line is the path of the saved plot.
    *_, warning, _ = capsys.readouterr().out.splitlines()
    assert "warning" in warning.lower()
    assert re.search(rf"\bmonth {month}\b", warning)
    assert re.search(rf"\byear {year}\b", warning)


def test_plot_is_saved_despite_a_shortfall(in_tmp_path: Path) -> None:
    assert cli.main(["--income", "0"]) == 0
    assert (in_tmp_path / "home_financing.pdf").is_file()


def test_no_warning_without_a_shortfall(
    capsys: pytest.CaptureFixture[str],
) -> None:
    # An income of 200,000 DKK a month is far above the expenses, loan
    # payment and home taxes (about 50,000 in year 1) in every year.
    assert cli.main(["--income", "200000"]) == 0
    out, err = capsys.readouterr()
    assert "warning" not in (out + err).lower()


def test_plot_is_saved_in_the_current_folder_by_default(
    in_tmp_path: Path,
) -> None:
    assert cli.main([]) == 0
    assert (in_tmp_path / "home_financing.pdf").is_file()


def test_output_option_creates_the_folder_and_saves_the_plot(
    tmp_path: Path,
) -> None:
    output_dir = tmp_path / "plots"
    assert cli.main(["--output", str(output_dir)]) == 0
    assert (output_dir / "home_financing.pdf").is_file()


def test_summary_ends_with_the_path_of_the_saved_plot(
    capsys: pytest.CaptureFixture[str],
) -> None:
    # README: "-o plots" prints "Saved plot to plots/home_financing.pdf.".
    assert cli.main(["-o", "plots"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[-1] == "Saved plot to plots/home_financing.pdf."
