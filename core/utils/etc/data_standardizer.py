from datetime import date, datetime
from decimal import Decimal, InvalidOperation


def normalize_whitespace_and_nulls(row: dict) -> dict:
    result = {}
    for key, value in row.items():
        if isinstance(value, str):
            value = value.strip()
            value = value if value != "" else None
        result[key] = value
    return result


def cast_column_types(row: dict, schema: dict) -> dict:
    column_types = {c["name"]: c["type"] for c in schema["columns"]}
    result = dict(row)
    for name, value in result.items():
        if value is None:
            continue
        result[name] = _cast(value, column_types.get(name, ""), name)
    return result


def assert_non_negative(row: dict, column: str) -> None:
    value = row.get(column)
    if value is not None and value < 0:
        raise ValueError(f"column '{column}' must not be negative, got {value}")


def _cast(value, column_type: str, column_name: str):
    column_type = column_type.upper()

    try:
        if "INT" in column_type:
            return int(value)
        if "NUMERIC" in column_type or "DECIMAL" in column_type:
            return Decimal(str(value))
        if "DOUBLE" in column_type or "FLOAT" in column_type or "REAL" in column_type:
            return float(value)
        if "BOOL" in column_type:
            if isinstance(value, bool):
                return value
            return str(value).strip().lower() in ("true", "1", "yes")
        if "TIMESTAMP" in column_type or "DATE" in column_type:
            if isinstance(value, (datetime, date)):
                return value
            return datetime.fromisoformat(str(value))
    except (ValueError, InvalidOperation) as exc:
        raise ValueError(f"Column '{column_name}': cannot cast {value!r} to {column_type}") from exc

    return value
