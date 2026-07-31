from pyspark.sql import functions as F

from adapters.base import SourceAdapter
from core.utils.etc.data_standardizer import cast_column_types, normalize_whitespace_and_nulls
from core.utils.spark.iceberg import write_staging, write_warehouse
from core.utils.spark.session import get_spark_session

EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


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

    invalid = (
        df.where(F.col("email").isNotNull() & ~F.col("email").rlike(EMAIL_PATTERN))
        .select("customer_id", "email")
        .first()
    )
    if invalid is not None:
        raise ValueError(f"customer row {invalid[0]}: invalid email '{invalid[1]}'")

    df = df.withColumn(
        "country", F.when(F.col("country").isNotNull(), F.initcap("country")).otherwise(F.col("country"))
    )
    df = df.withColumn("state", F.when(F.col("state").isNotNull(), F.upper("state")).otherwise(F.col("state")))

    ctx["row_count"] = write_warehouse(spark, df, ctx["resource"])
    return ctx
