"""create least-privilege airflow_pipeline role

Revision ID: 7a4d449afb30
Revises: a42ab9604203
Create Date: 2026-07-27 14:22:39.511563

"""
import os
from pathlib import Path
from typing import Sequence, Union

from alembic import op
from dotenv import dotenv_values

revision: str = '7a4d449afb30'
down_revision: Union[str, Sequence[str], None] = 'a42ab9604203'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ROLE = "airflow_pipeline"


def _role_password() -> str:
    env_path = Path(__file__).resolve().parents[2] / ".env"
    value = os.environ.get("AIRFLOW_PIPELINE_ROLE_PASSWORD") or dotenv_values(env_path).get(
        "AIRFLOW_PIPELINE_ROLE_PASSWORD"
    )
    if not value:
        raise RuntimeError(
            "AIRFLOW_PIPELINE_ROLE_PASSWORD is not set - add it to metadata_store/.env "
            "(see metadata_store/.env.example) before running this migration. It must match "
            "POSTGRES_PASSWORD in the runtime .env files (root .env / api/.env)."
        )
    return value


def upgrade() -> None:
    role_password = _role_password()
    op.execute(
        f"""
        DO $$
        BEGIN
           IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = '{ROLE}') THEN
              CREATE ROLE {ROLE} WITH LOGIN PASSWORD '{role_password}';
           END IF;
        END
        $$;
        """
    )

    op.execute(f"GRANT CONNECT ON DATABASE chinook TO {ROLE}")

    op.execute(f"GRANT USAGE ON SCHEMA public TO {ROLE}")
    op.execute(f"GRANT SELECT ON ALL TABLES IN SCHEMA public TO {ROLE}")

    op.execute(f"GRANT USAGE ON SCHEMA metadata TO {ROLE}")
    op.execute(f"GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA metadata TO {ROLE}")
    op.execute(f"GRANT USAGE ON ALL SEQUENCES IN SCHEMA metadata TO {ROLE}")


def downgrade() -> None:
    op.execute(f"REVOKE ALL ON ALL TABLES IN SCHEMA metadata FROM {ROLE}")
    op.execute(f"REVOKE ALL ON ALL SEQUENCES IN SCHEMA metadata FROM {ROLE}")
    op.execute(f"REVOKE USAGE ON SCHEMA metadata FROM {ROLE}")
    op.execute(f"REVOKE ALL ON ALL TABLES IN SCHEMA public FROM {ROLE}")
    op.execute(f"REVOKE USAGE ON SCHEMA public FROM {ROLE}")
    op.execute(f"REVOKE CONNECT ON DATABASE chinook FROM {ROLE}")
    op.execute(f"DROP ROLE IF EXISTS {ROLE}")
