import sys

import pytest

import plot_home_financing


@pytest.mark.xfail(strict=True)
def test_help_lists_the_config_fields(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(sys, "argv", ["plot_home_financing.py", "--help"])
    with pytest.raises(SystemExit) as exc_info:
        plot_home_financing._params_from_cli()
    assert exc_info.value.code == 0
    assert "--wage_growth_rate" in capsys.readouterr().out
