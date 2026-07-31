from pyspark.sql import SparkSession

from utils.config import settings

CATALOG = "iceberg"

_PACKAGES = ",".join(
    [
        "org.apache.iceberg:iceberg-spark-runtime-3.5_2.12:1.8.1",
        "org.apache.iceberg:iceberg-aws-bundle:1.8.1",
        "org.postgresql:postgresql:42.7.4",
    ]
)

_spark: SparkSession | None = None


def _require(value: str | None, env_var: str) -> str:
    if not value:
        raise RuntimeError(f"{env_var} is not set - required to build the Spark session")
    return value


def get_spark_session() -> SparkSession:
    global _spark
    if _spark is not None:
        return _spark

    minio_endpoint = _require(settings.minio_endpoint, "MINIO_ENDPOINT")
    minio_access_key = _require(settings.minio_access_key, "MINIO_ACCESS_KEY")
    minio_secret_key = _require(settings.minio_secret_key, "MINIO_SECRET_KEY")
    minio_bucket = _require(settings.minio_bucket, "MINIO_BUCKET")
    catalog_user = _require(settings.iceberg_catalog_user, "ICEBERG_CATALOG_USER")
    catalog_password = _require(settings.iceberg_catalog_password, "ICEBERG_CATALOG_PASSWORD")

    _spark = (
        SparkSession.builder.appName("agentic-data-platform")
        .master("local[*]")
        .config("spark.jars.packages", _PACKAGES)
        .config(
            "spark.sql.extensions",
            "org.apache.iceberg.spark.extensions.IcebergSparkSessionExtensions",
        )
        .config(f"spark.sql.catalog.{CATALOG}", "org.apache.iceberg.spark.SparkCatalog")
        .config(f"spark.sql.catalog.{CATALOG}.catalog-impl", "org.apache.iceberg.jdbc.JdbcCatalog")
        .config(f"spark.sql.catalog.{CATALOG}.uri", settings.iceberg_catalog_jdbc_url)
        .config(f"spark.sql.catalog.{CATALOG}.jdbc.user", catalog_user)
        .config(f"spark.sql.catalog.{CATALOG}.jdbc.password", catalog_password)
        .config(f"spark.sql.catalog.{CATALOG}.warehouse", f"s3://{minio_bucket}/")
        .config(f"spark.sql.catalog.{CATALOG}.io-impl", "org.apache.iceberg.aws.s3.S3FileIO")
        .config(f"spark.sql.catalog.{CATALOG}.s3.endpoint", minio_endpoint)
        .config(f"spark.sql.catalog.{CATALOG}.s3.access-key-id", minio_access_key)
        .config(f"spark.sql.catalog.{CATALOG}.s3.secret-access-key", minio_secret_key)
        .config(f"spark.sql.catalog.{CATALOG}.s3.path-style-access", "true")
        .config(f"spark.sql.catalog.{CATALOG}.client.region", "us-east-1")
        .getOrCreate()
    )
    return _spark
