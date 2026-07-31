import re

from pyspark.sql import DataFrame
from pyspark.sql import functions as F

NULL_LIKE = ("", "-", "none", "null")

_DECIMAL_RE = re.compile(r"\((\d+)\s*,\s*(\d+)\)")
_TYPE_MAP = [
    ("INT", "int"),
    ("DOUBLE", "double"),
    ("FLOAT", "double"),
    ("REAL", "double"),
    ("BOOL", "boolean"),
    ("TIMESTAMP", "timestamp"),
    ("DATE", "date"),
]


def normalize_whitespace_and_nulls(df: DataFrame) -> DataFrame:
    columns = []
    for name, dtype in df.dtypes:
        col = F.col(f"`{name}`")
        if dtype == "string":
            col = F.when(
                col.isNull() | F.lower(F.trim(col)).isin(*NULL_LIKE),
                F.lit(None),
            ).otherwise(F.trim(col))
        columns.append(col.alias(name))
    return df.select(columns)


def cast_column_types(df: DataFrame, schema: dict) -> DataFrame:
    column_types = {c["name"]: c["type"] for c in schema["columns"]}
    result = df
    for name, column_type in column_types.items():
        if name not in result.columns:
            continue
        target = _spark_type(column_type)
        col = F.col(f"`{name}`")
        cast_col = col.cast(target)
        bad = result.where(col.isNotNull() & cast_col.isNull()).select(col).first()
        if bad is not None:
            raise ValueError(f"column '{name}': cannot cast {bad[0]!r} to {target}")
        result = result.withColumn(name, cast_col)
    return result


def assert_non_negative(df: DataFrame, column: str) -> None:
    bad = df.where(F.col(f"`{column}`") < 0).select(column).first()
    if bad is not None:
        raise ValueError(f"column '{column}' must not be negative, got {bad[0]}")


def _spark_type(column_type: str) -> str:
    upper = column_type.upper()
    if "NUMERIC" in upper or "DECIMAL" in upper:
        m = _DECIMAL_RE.search(upper)
        return f"decimal({m.group(1)},{m.group(2)})" if m else "decimal(18,4)"
    for needle, spark_type in _TYPE_MAP:
        if needle in upper:
            return spark_type
    return "string"
