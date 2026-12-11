# Tests of the research script scripts/real_estate_returns.py.
#
# The script's only public function is main(), which fetches about 36,000
# Boliga pages; the format of those pages is not specified, so main() is
# not tested through a faked network. The tests below call the private
# helper _save_table directly: a finding under architecture.md,
# Docstrings rule 4, to be resolved by the planned market_data.py rework.
#
# Spec missing: the module docstring names the output file and its sort
# key, but not the CSV's columns. The tests below assert the current
# columns and are replaced once the spec states them.

import csv
from pathlib import Path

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


def test_save_table_writes_header_and_rows(tmp_path: Path) -> None:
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


def test_save_table_writes_only_the_header_without_data(
    tmp_path: Path,
) -> None:
    path = tmp_path / "returns.csv"
    real_estate_returns._save_table([], path)
    assert _read_rows(path) == [_COLUMNS]
