import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from adapters.base import SourceAdapter
from core.utils.schema.schema_extractor import get_file_schema, read_records

EXTENSIONS = ("csv", "json")


class FileAdapter(SourceAdapter):
    def __init__(self, base_path: str):
        self._base_path = Path(base_path)

    def fetch(self, resource: str, limit: int = 100) -> list[dict]:
        path = self._resolve_path(resource)
        return read_records(path)[:limit]

    def get_schema(self, resource: str) -> dict:
        path = self._resolve_path(resource)
        return get_file_schema(path, resource)

    def health(self) -> bool:
        return self._base_path.exists() and self._base_path.is_dir() and os.access(self._base_path, os.R_OK)

    def _resolve_path(self, resource: str) -> Path:
        for ext in EXTENSIONS:
            path = self._base_path / f"{resource}.{ext}"
            if path.exists():
                return path
        attempted = [str(self._base_path / f"{resource}.{ext}") for ext in EXTENSIONS]
        raise FileNotFoundError(f"No file found for resource '{resource}', tried: {attempted}")
