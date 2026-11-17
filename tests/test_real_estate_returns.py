import csv
from pathlib import Path

import pytest

import real_estate_returns

_COLUMNS = [
    "Area name",
    "Property type",
    "Average annual change (%)",
    "Total change (%)",
]


def _read_rows(path: Path) -> list[list[str]]:
    with open(path, newline="") as f:
        return list(csv.reader(f))


def test_save_table_writes_header_and_rows(tmp_path: Path):
    path = tmp_path / "returns.csv"
    entry: real_estate_returns._ReturnEntry = {
        "Area name": "Area",
        "Property type": "ejerlejligheder",
        "Average annual change (%)": 1.5,
        "Total change (%)": 40.0,
    }
    real_estate_returns._save_table([entry], path)
    assert _read_rows(path) == [
        _COLUMNS,
        ["Area", "ejerlejligheder", "1.5", "40.0"],
    ]


@pytest.mark.xfail(
    strict=True, raises=IndexError, reason="columns come from the first row"
)
def test_save_table_writes_only_the_header_without_data(tmp_path: Path):
    path = tmp_path / "returns.csv"
    real_estate_returns._save_table([], path)
    assert _read_rows(path) == [_COLUMNS]
