from pathlib import Path

import pytest

from dk_home_financing import cli
from dk_home_financing.home_financing import FRACTION, Config


def test_help_lists_the_config_fields(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as exc_info:
        cli.main(["--help"])
    assert exc_info.value.code == 0
    out = capsys.readouterr().out
    assert out.startswith("usage: homefin")
    assert "-p PRICE, --price PRICE" in out
    assert "--wage-growth PCT" in out
    assert "--wage_growth_rate" not in out
    assert "--adults {1,2}" in out


def test_unaffordable_scenario_exits_with_a_message(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert cli.main(["--cash", "0"]) == 1
    assert "Not affordable" in capsys.readouterr().err


def test_dashed_options_set_the_config_fields() -> None:
    cfg, _ = cli._params_from_cli(["--cash", "123", "--adults", "1"])
    assert cfg.init_cash == pytest.approx(123.0)
    assert cfg.n_adults == 1


def test_n_adults_rejects_values_outside_its_choices(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as exc_info:
        cli.main(["--adults", "3"])
    assert exc_info.value.code == 2
    # Newer Python patch releases quote the value ('3'); match either.
    err = capsys.readouterr().err
    assert "argument --adults: invalid choice:" in err
    assert "(choose from 1, 2)" in err


def test_plot_is_saved_in_the_current_folder_by_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    assert cli.main([]) == 0
    assert (tmp_path / "home_financing.pdf").is_file()


def test_output_option_creates_the_folder_and_saves_the_plot(
    tmp_path: Path,
) -> None:
    output_dir = tmp_path / "plots"
    assert cli.main(["--output", str(output_dir)]) == 0
    assert (output_dir / "home_financing.pdf").is_file()


def test_invalid_values_exit_with_a_message_per_option(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as exc_info:
        cli.main(["-p", "0", "--cash", "-1"])
    assert exc_info.value.code == 2
    err = capsys.readouterr().err
    assert (
        "homefin: error: argument -p/--price: Input should be greater"
        " than 0; argument --cash: Input should be greater than or"
        " equal to 0"
    ) in err
    assert "Traceback" not in err


def test_inconsistent_values_exit_with_the_validator_message(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as exc_info:
        cli.main(["--years", "10", "--interest-only", "10"])
    assert exc_info.value.code == 2
    assert (
        "homefin: error: the interest-only period must be shorter than the"
        " years simulated" in capsys.readouterr().err
    )


def test_summary_rounds_amounts_and_has_no_stray_parenthesis(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # An initial cash amount with more than two decimals.
    argv = ["--cash", "5100000.123", "-o", str(tmp_path)]
    assert cli.main(argv) == 0
    out = capsys.readouterr().out
    assert "- Invest 34418.87 DKK " in out
    assert "invest the residual household income." in out
    assert "household income)." not in out


def test_every_config_field_has_its_own_option_names() -> None:
    assert cli._OPTION_NAMES.keys() == Config.model_fields.keys()
    names = [name for names in cli._OPTION_NAMES.values() for name in names]
    assert len(names) == len(set(names))
    assert not {"-h", "--help", "-o", "--output"} & set(names)


def test_short_flags_set_the_common_parameters(tmp_path: Path) -> None:
    cfg, output_dir = cli._params_from_cli(
        ["-p", "6e6", "-l", "4.8e6", "-a", "5", "-o", str(tmp_path)]
    )
    assert cfg.home_price == pytest.approx(6e6)
    assert cfg.loan_amount == pytest.approx(4.8e6)
    assert cfg.home_appreciation_rate == pytest.approx(0.05)
    assert output_dir == tmp_path


def test_every_config_field_is_in_exactly_one_help_group() -> None:
    grouped = [name for names in cli._OPTION_GROUPS.values() for name in names]
    assert sorted(grouped) == sorted(Config.model_fields)


def test_help_shows_the_options_under_group_headings(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit):
        cli.main(["--help"])
    out = capsys.readouterr().out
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
    with pytest.raises(SystemExit):
        cli.main(["--help"])
    # argparse wraps the help texts; compare without line breaks.
    out = " ".join(capsys.readouterr().out.split())
    assert out.count("(default: ") == len(Config.model_fields) + 1
    assert "The home price (default: 10000000)" in out
    assert "(default: 2)" in out
    assert "(default: 7%)" in out


def test_every_rate_field_is_marked_as_a_fraction() -> None:
    for name, field in Config.model_fields.items():
        is_rate = name.endswith("_rate")
        assert (field.json_schema_extra == FRACTION) == is_rate, name


def test_rates_are_entered_in_percent() -> None:
    cfg, _ = cli._params_from_cli(["--inflation", "2", "--loan-rate", "4.5"])
    assert cfg.inflation_rate == pytest.approx(0.02)
    assert cfg.loan_interest_rate == pytest.approx(0.045)


def test_options_not_given_keep_the_config_defaults() -> None:
    cfg, _ = cli._params_from_cli([])
    assert cfg == Config()


def test_help_shows_rates_in_percent(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit):
        cli.main(["--help"])
    out = " ".join(capsys.readouterr().out.split())
    assert "--inflation PCT" in out
    assert "(default: 2%)" in out
    assert "(default: 7%)" in out
    assert "0.02" not in out


def test_rate_limits_are_reported_in_percent(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as exc_info:
        cli.main(["--inflation", "-100", "--loan-rate", "-1"])
    assert exc_info.value.code == 2
    err = capsys.readouterr().err
    assert (
        "argument --inflation: Input should be greater than -100%;"
        " argument --loan-rate: Input should be greater than or equal to"
        " 0%"
    ) in err
