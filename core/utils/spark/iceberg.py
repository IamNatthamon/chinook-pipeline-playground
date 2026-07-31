from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

from core.utils.spark.session import CATALOG


def to_all_string(df: DataFrame) -> DataFrame:
    return df.select([F.col(f"`{c}`").cast("string").alias(c) for c in df.columns])


def ensure_namespace(spark: SparkSession, namespace: str) -> None:
    spark.sql(f"CREATE NAMESPACE IF NOT EXISTS {CATALOG}.{namespace}")


def ensure_table(spark: SparkSession, full_table_name: str, ddl_sql: str) -> None:
    if not spark.catalog.tableExists(full_table_name):
        spark.sql(ddl_sql)


def write_overwrite(spark: SparkSession, df: DataFrame, full_table_name: str, view_name: str) -> None:
    df.createOrReplaceTempView(view_name)
    cols_sql = ", ".join(f"`{c}`" for c in df.columns)
    spark.sql(f"INSERT OVERWRITE {full_table_name} SELECT {cols_sql} FROM {view_name}")


def write_staging(spark: SparkSession, df: DataFrame, resource: str) -> None:
    string_df = to_all_string(df)
    full_table_name = f"{CATALOG}.staging.{resource}"
    cols_sql = ", ".join(f"`{c}` STRING" for c in string_df.columns)
    ensure_namespace(spark, "staging")
    ensure_table(spark, full_table_name, f"CREATE TABLE {full_table_name} ({cols_sql}) USING iceberg")
    write_overwrite(spark, string_df, full_table_name, f"{resource}_staging")


def write_warehouse(
    spark: SparkSession, df: DataFrame, resource: str, *, partition_by: str | None = None
) -> int:
    full_table_name = f"{CATALOG}.warehouse.{resource}"
    cols_sql = ", ".join(f"`{name}` {dtype.upper()}" for name, dtype in df.dtypes)
    ddl = f"CREATE TABLE {full_table_name} ({cols_sql}) USING iceberg"
    if partition_by:
        ddl += f" PARTITIONED BY ({partition_by})"
    ensure_namespace(spark, "warehouse")
    ensure_table(spark, full_table_name, ddl)
    write_overwrite(spark, df, full_table_name, f"{resource}_warehouse")
    return df.count()
