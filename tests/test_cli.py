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
    assert "--wage_growth_rate" in out


def test_unaffordable_scenario_exits_with_a_message(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert cli.main(["--init_cash", "0"]) == 1
    assert "Not affordable" in capsys.readouterr().err
