from pyspark.sql import functions as F

from adapters.base import SourceAdapter
from core.utils.etc.data_standardizer import assert_non_negative, cast_column_types, normalize_whitespace_and_nulls
from core.utils.spark.iceberg import write_staging, write_warehouse
from core.utils.spark.session import get_spark_session


def init_transform(ctx: dict) -> dict:
    return ctx


def update_transform(ctx: dict, adapter: SourceAdapter, resource: str) -> dict:
    spark = get_spark_session()
    df = normalize_whitespace_and_nulls(adapter.fetch(resource))
    write_staging(spark, df, resource)
    ctx["df"] = df
    ctx["schema"] = adapter.get_schema(resource)
    return ctx


def finalize_transform(ctx: dict) -> dict:
    spark = get_spark_session()
    df = cast_column_types(ctx.pop("df"), ctx.pop("schema"))

    bad = df.where(F.col("quantity") <= 0).select("invoice_line_id", "quantity").first()
    if bad is not None:
        raise ValueError(f"invoice_line row {bad[0]}: quantity must be > 0, got {bad[1]}")

    assert_non_negative(df, "unit_price")

    ctx["row_count"] = write_warehouse(spark, df, ctx["resource"], partition_by="bucket(16, invoice_id)")
    return ctx
