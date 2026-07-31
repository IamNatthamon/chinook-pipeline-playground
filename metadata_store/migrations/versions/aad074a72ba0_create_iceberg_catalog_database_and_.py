"""create iceberg catalog database and role

Revision ID: aad074a72ba0
Revises: 7a4d449afb30
Create Date: 2026-07-31 15:00:00.000000

"""
import os
from pathlib import Path
from typing import Sequence, Union

import psycopg2
from dotenv import dotenv_values

revision: str = 'aad074a72ba0'
down_revision: Union[str, Sequence[str], None] = '7a4d449afb30'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ROLE = "iceberg_catalog_owner"
DATABASE = "iceberg_catalog"


def _env_file_values() -> dict:
    env_path = Path(__file__).resolve().parents[2] / ".env"
    return dotenv_values(env_path)


def _catalog_password() -> str:
    values = _env_file_values()
    value = os.environ.get("ICEBERG_CATALOG_PASSWORD") or values.get("ICEBERG_CATALOG_PASSWORD")
    if not value:
        raise RuntimeError(
            "ICEBERG_CATALOG_PASSWORD is not set - add it to metadata_store/.env "
            "(see metadata_store/.env.example) before running this migration."
        )
    return value


def _superuser_connect(dbname: str):
    values = _env_file_values()
    conn = psycopg2.connect(
        host=os.environ.get("POSTGRES_HOST") or values.get("POSTGRES_HOST"),
        port=os.environ.get("POSTGRES_PORT") or values.get("POSTGRES_PORT"),
        user=os.environ.get("POSTGRES_USER") or values.get("POSTGRES_USER"),
        password=os.environ.get("POSTGRES_PASSWORD") or values.get("POSTGRES_PASSWORD"),
        dbname=dbname,
    )
    conn.autocommit = True
    return conn


def upgrade() -> None:
    catalog_password = _catalog_password()

    conn = _superuser_connect(dbname="chinook")
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_catalog.pg_roles WHERE rolname = %s", (ROLE,))
            if cur.fetchone() is None:
                cur.execute(f"CREATE ROLE {ROLE} WITH LOGIN PASSWORD %s", (catalog_password,))

            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (DATABASE,))
            if cur.fetchone() is None:
                cur.execute(f"CREATE DATABASE {DATABASE} OWNER {ROLE}")
    finally:
        conn.close()


def downgrade() -> None:
    conn = _superuser_connect(dbname="chinook")
    try:
        with conn.cursor() as cur:
            cur.execute(f"DROP DATABASE IF EXISTS {DATABASE} WITH (FORCE)")
            cur.execute(f"DROP ROLE IF EXISTS {ROLE}")
    finally:
        conn.close()
