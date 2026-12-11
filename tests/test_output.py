from pathlib import Path

import pytest

from dk_home_financing.output import OutputManager


def test_file_path_is_under_base_dir(tmp_path: Path) -> None:
    output = OutputManager(base_dir=str(tmp_path))
    path = output.file_path("plot.pdf")
    assert path == tmp_path / "plot.pdf"


def test_relative_base_dir_is_taken_from_the_working_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    output = OutputManager(base_dir="outputs")
    path = output.file_path("plot.pdf")
    assert (tmp_path / "outputs").is_dir()
    assert path.resolve() == (tmp_path / "outputs" / "plot.pdf").resolve()


def test_file_path_creates_parent_dirs_but_not_the_file(
    tmp_path: Path,
) -> None:
    output = OutputManager(base_dir=str(tmp_path / "out"))
    path = output.file_path("plot.pdf")
    assert path.parent.is_dir()
    assert not path.exists()


def test_folders_inside_the_filename_are_created_too(
    tmp_path: Path,
) -> None:
    output = OutputManager(base_dir=str(tmp_path / "out"))
    path = output.file_path("plots/2026/plot.pdf")
    assert path == tmp_path / "out" / "plots" / "2026" / "plot.pdf"
    assert path.parent.is_dir()


def test_requesting_a_path_twice_does_not_fail(tmp_path: Path) -> None:
    output = OutputManager(base_dir=str(tmp_path))
    first = output.file_path("plot.pdf")
    second = output.file_path("plot.pdf")
    assert first == second


def test_returned_path_is_writable(tmp_path: Path) -> None:
    output = OutputManager(base_dir=str(tmp_path))
    path = output.file_path("results.csv")
    path.write_text("a,b\n1,2\n")
    assert path.read_text() == "a,b\n1,2\n"
