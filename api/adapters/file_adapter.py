import os
from pathlib import Path

from pyspark.sql import DataFrame
from pyspark.sql.types import StructType

from adapters.base import SourceAdapter
from core.utils.spark.session import get_spark_session

EXTENSIONS = ("csv", "json")


class FileAdapter(SourceAdapter):
    def __init__(self, base_path: str):
        self._base_path = Path(base_path)

    def fetch(self, resource: str, limit: int | None = None) -> DataFrame:
        df = self._read(resource)
        return df.limit(limit) if limit else df

    def get_schema(self, resource: str) -> dict:
        return _to_schema_dict(resource, self._read(resource).schema)

    def health(self) -> bool:
        return self._base_path.exists() and self._base_path.is_dir() and os.access(self._base_path, os.R_OK)

    def _read(self, resource: str) -> DataFrame:
        path = self._resolve_path(resource)
        spark = get_spark_session()
        if path.suffix == ".csv":
            return spark.read.csv(str(path), header=True, inferSchema=True)
        return spark.read.option("multiLine", "true").json(str(path))

    def _resolve_path(self, resource: str) -> Path:
        for ext in EXTENSIONS:
            path = self._base_path / f"{resource}.{ext}"
            if path.exists():
                return path
        attempted = [str(self._base_path / f"{resource}.{ext}") for ext in EXTENSIONS]
        raise FileNotFoundError(f"No file found for resource '{resource}', tried: {attempted}")


def _to_schema_dict(resource: str, schema: StructType) -> dict:
    columns = [
        {
            "name": field.name,
            "type": field.dataType.simpleString().upper(),
            "nullable": field.nullable,
            "primary_key": False,
        }
        for field in schema.fields
    ]
    return {"resource": resource, "columns": columns, "foreign_keys": []}
