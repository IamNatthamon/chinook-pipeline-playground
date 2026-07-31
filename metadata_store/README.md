# metadata_store

Alembic migrations for the `metadata` Postgres schema.

## Why there are two `.env` files

This project deliberately uses two separate database connections:

- **`api/.env`** (and root **`.env`**, loaded into Airflow containers) — the
  **runtime** connection, used by the API and Airflow (DAGs, `driver.py`,
  `postgres_adapter`, `file_adapter`). Runs as `airflow_pipeline`, a
  least-privilege role: `SELECT`-only on Chinook's tables, `SELECT`/`INSERT`/
  `UPDATE`-only (no `DELETE`, no `DROP`) on the `metadata` schema.
- **`metadata_store/.env`** — the **migration** connection, used only by
  Alembic (`alembic upgrade`/`downgrade`/`revision`) to run schema DDL. Runs
  as the Postgres superuser, since `airflow_pipeline` has no `CREATE`/`ALTER`
  privileges by design.

Never point `metadata_store/.env` at the runtime role, and never point the
runtime `.env` files at the superuser - see
`metadata_store/migrations/env.py` for where this split is wired.
