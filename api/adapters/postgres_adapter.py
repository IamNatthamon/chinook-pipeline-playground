from sqlalchemy import Engine, MetaData, Table, inspect, text
from sqlalchemy.exc import NoSuchTableError

from adapters.base import SourceAdapter
from database import engine as default_engine


class PostgresAdapter(SourceAdapter):
    def __init__(self, engine: Engine | None = None):
        self._engine = engine or default_engine

    def fetch(self, resource: str, limit: int = 100) -> list[dict]:
        table = self._reflect_table(resource)
        with self._engine.connect() as conn:
            rows = conn.execute(table.select().limit(limit))
            return [dict(row._mapping) for row in rows]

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

    def _reflect_table(self, resource: str) -> Table:
        try:
            return Table(resource, MetaData(), autoload_with=self._engine)
        except NoSuchTableError as exc:
            raise ValueError(f"Unknown resource: {resource}") from exc
