import csv
import json
from pathlib import Path


def read_records(path: Path) -> list[dict]:
    if path.suffix == ".csv":
        with path.open(newline="") as f:
            return list(csv.DictReader(f))

    if path.suffix == ".json":
        data = json.loads(path.read_text())
        if not isinstance(data, list):
            raise ValueError(f"{path}: JSON root must be a list of records, got {type(data).__name__}")
        return data

    raise ValueError(f"Unsupported file type: {path.suffix}")


def get_file_schema(path: Path, resource: str) -> dict:
    records = read_records(path)
    if not records:
        return {"resource": resource, "columns": [], "foreign_keys": []}

    columns = []
    for key in records[0].keys():
        values = [row.get(key) for row in records]
        columns.append(
            {
                "name": key,
                "type": _infer_type(values),
                "nullable": any(v is None or v == "" for v in values),
                "primary_key": False,
            }
        )

    return {"resource": resource, "columns": columns, "foreign_keys": []}


def _infer_type(values: list) -> str:
    present = [v for v in values if v not in (None, "")]
    if not present:
        return "TEXT"
    if all(_is_int(v) for v in present):
        return "INTEGER"
    if all(_is_float(v) for v in present):
        return "FLOAT"
    if all(str(v).lower() in ("true", "false") for v in present):
        return "BOOLEAN"
    return "TEXT"


def _is_int(value) -> bool:
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return True
    try:
        int(str(value))
        return True
    except ValueError:
        return False


def _is_float(value) -> bool:
    if isinstance(value, bool):
        return False
    if isinstance(value, (int, float)):
        return True
    try:
        float(str(value))
        return True
    except ValueError:
        return False
