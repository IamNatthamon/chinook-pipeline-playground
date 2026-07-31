from pyspark.sql import functions as F

from adapters.base import SourceAdapter
from core.utils.etc.data_standardizer import cast_column_types, normalize_whitespace_and_nulls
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

    total_seconds = (F.col("milliseconds") / F.lit(1000)).cast("long")
    minutes = (total_seconds / F.lit(60)).cast("long")
    seconds = total_seconds % F.lit(60)
    df = df.withColumn(
        "duration_formatted",
        F.when(F.col("milliseconds").isNotNull(), F.format_string("%d:%02d", minutes, seconds)),
    )

    ctx["row_count"] = write_warehouse(spark, df, ctx["resource"])
    return ctx
