from pyspark.sql import DataFrame
from sqlalchemy import Engine, inspect, text

from adapters.base import SourceAdapter
from core.utils.spark.session import get_spark_session
from database import engine as default_engine
from utils.config import settings


class PostgresAdapter(SourceAdapter):
    def __init__(self, engine: Engine | None = None):
        self._engine = engine or default_engine

    def fetch(self, resource: str, limit: int | None = None) -> DataFrame:
        spark = get_spark_session()
        df = spark.read.jdbc(
            url=settings.postgres_jdbc_url,
            table=resource,
            properties={
                "user": settings.postgres_user,
                "password": settings.postgres_password,
                "driver": "org.postgresql.Driver",
            },
        )
        return df.limit(limit) if limit else df

    def get_schema(self, resource: str) -> dict:
        inspector = inspect(self._engine)
        if resource not in inspector.get_table_names():
            raise ValueError(f"Unknown resource: {resource}")

        pk_columns = set(inspector.get_pk_constraint(resource)["constrained_columns"])
        columns = [
            {
                "name": column["name"],
                "type": str(column["type"]),
                "nullable": column["nullable"],
                "primary_key": column["name"] in pk_columns,
            }
            for column in inspector.get_columns(resource)
        ]
        foreign_keys = [
            {
                "column": fk["constrained_columns"][0],
                "ref_table": fk["referred_table"],
                "ref_column": fk["referred_columns"][0],
            }
            for fk in inspector.get_foreign_keys(resource)
        ]

        return {"resource": resource, "columns": columns, "foreign_keys": foreign_keys}

    def health(self) -> bool:
        try:
            with self._engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True
        except Exception:
            return False
