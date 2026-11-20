from pathlib import Path

import pytest

from dk_home_financing import cli


def test_help_lists_the_config_fields(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as exc_info:
        cli.main(["--help"])
    assert exc_info.value.code == 0
    out = capsys.readouterr().out
    assert out.startswith("usage: homefin")
    assert "--wage-growth-rate" in out
    assert "--wage_growth_rate" not in out


def test_unaffordable_scenario_exits_with_a_message(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert cli.main(["--init-cash", "0"]) == 1
    assert "Not affordable" in capsys.readouterr().err


def test_dashed_options_set_the_config_fields() -> None:
    cfg, _ = cli._params_from_cli(["--init-cash", "123", "--n-adults", "1"])
    assert cfg.init_cash == pytest.approx(123.0)
    assert cfg.n_adults == 1


def test_n_adults_rejects_values_outside_its_choices(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as exc_info:
        cli.main(["--n-adults", "3"])
    assert exc_info.value.code == 2
    assert "invalid choice: 3 (choose from 1, 2)" in capsys.readouterr().err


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
        cli.main(["--home-price", "0", "--init-cash", "-1"])
    assert exc_info.value.code == 2
    err = capsys.readouterr().err
    assert (
        "homefin: error: argument --home-price: Input should be greater"
        " than 0; argument --init-cash: Input should be greater than or"
        " equal to 0"
    ) in err
    assert "Traceback" not in err


def test_inconsistent_values_exit_with_the_validator_message(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as exc_info:
        cli.main(["--n-years", "10", "--interest-only-years", "10"])
    assert exc_info.value.code == 2
    assert (
        "homefin: error: interest_only_years must be less than n_years"
        in capsys.readouterr().err
    )


@pytest.mark.xfail(strict=True)
def test_summary_rounds_amounts_and_has_no_stray_parenthesis(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # An initial cash amount with more than two decimals.
    argv = ["--init-cash", "5100000.123", "--output", str(tmp_path)]
    assert cli.main(argv) == 0
    out = capsys.readouterr().out
    assert "- Invest 34418.87 DKK " in out
    assert "invest the residual household income." in out
    assert "income)." not in out
