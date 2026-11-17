from pathlib import Path


class OutputManager:
    def __init__(self, base_dir: str):
        self._base_dir = Path(base_dir)

    def _prepare(self, path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    def file_path(self, filename: str) -> Path:
        return self._prepare(self._base_dir / filename)

    def cache_path(self, filename: str) -> Path:
        return self._prepare(self._base_dir / "cache" / filename)
