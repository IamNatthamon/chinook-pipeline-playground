import sys
from logging.config import fileConfig
from pathlib import Path

from sqlalchemy import engine_from_config
from sqlalchemy import pool

from alembic import context

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "api"))

from models import metadata  # noqa: E402,F401
from models.base import Base  # noqa: E402
from utils.config import Settings  # noqa: E402

# Migrations need DDL privileges (CREATE/ALTER/role management), so they run
# under their own privileged connection - metadata_store/.env - never the
# runtime connection (api/.env, root .env), which is deliberately restricted
# to a least-privilege role. Do not swap this back to the shared `settings`.
migration_settings = Settings(_env_file=str(Path(__file__).resolve().parents[1] / ".env"))

config = context.config
config.set_main_option("sqlalchemy.url", migration_settings.database_url)

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def include_object(object, name, type_, reflected, compare_to):
    if type_ == "table":
        return object.schema == "metadata"
    return True


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        include_object=include_object,
        include_schemas=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            include_object=include_object,
            include_schemas=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
