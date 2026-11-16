from pathlib import Path

from dk_home_financing.output import OutputManager


def test_file_path_is_under_output_type_dir(tmp_path: Path):
    output = OutputManager("home_financing", base_dir=str(tmp_path))
    path = output.file_path("plot.pdf")
    assert path == tmp_path / "home_financing" / "plot.pdf"


def test_file_path_is_under_base_dir_without_output_type_dir(tmp_path: Path):
    output = OutputManager(None, base_dir=str(tmp_path))
    path = output.file_path("plot.pdf")
    assert path == tmp_path / "plot.pdf"


def test_cache_path_is_in_cache_subdir(tmp_path: Path):
    output = OutputManager("home_financing", base_dir=str(tmp_path))
    path = output.cache_path("data.pkl")
    assert path == tmp_path / "home_financing" / "cache" / "data.pkl"


def test_file_path_creates_parent_dirs_but_not_the_file(tmp_path: Path):
    output = OutputManager("home_financing", base_dir=str(tmp_path / "out"))
    path = output.file_path("plot.pdf")
    assert path.parent.is_dir()
    assert not path.exists()


def test_cache_path_creates_cache_dir(tmp_path: Path):
    output = OutputManager("home_financing", base_dir=str(tmp_path))
    path = output.cache_path("data.pkl")
    assert path.parent.is_dir()


def test_requesting_a_path_twice_does_not_fail(tmp_path: Path):
    output = OutputManager("home_financing", base_dir=str(tmp_path))
    first = output.file_path("plot.pdf")
    second = output.file_path("plot.pdf")
    assert first == second


def test_returned_path_is_writable(tmp_path: Path):
    output = OutputManager("home_financing", base_dir=str(tmp_path))
    path = output.file_path("results.csv")
    path.write_text("a,b\n1,2\n")
    assert path.read_text() == "a,b\n1,2\n"
