"""Paths for the files the research scripts write."""

from pathlib import Path


class OutputManager:
    """Build file paths under `base_dir`.

    A relative `base_dir` is taken from the working directory.
    """

    def __init__(self, base_dir: str) -> None:
        self._base_dir = Path(base_dir)

    def _prepare(self, path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    def file_path(self, filename: str) -> Path:
        """Return the path of `filename`, creating its parent folders."""
        return self._prepare(self._base_dir / filename)
