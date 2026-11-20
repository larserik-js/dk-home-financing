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
    cfg = cli._params_from_cli(["--init-cash", "123", "--n-adults", "1"])
    assert cfg.init_cash == pytest.approx(123.0)
    assert cfg.n_adults == 1


def test_n_adults_rejects_values_outside_its_choices(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as exc_info:
        cli.main(["--n-adults", "3"])
    assert exc_info.value.code == 2
    assert "invalid choice: 3 (choose from 1, 2)" in capsys.readouterr().err
