"""
Alembic environment configuration.

- Reads DATABASE_URL from environment so credentials are never hardcoded.
- Imports all SQLAlchemy models so Alembic can detect schema changes via
  autogenerate (alembic revision --autogenerate).
"""

import os
from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

# ── Import models to register their metadata with Base ───────────────────────
# Every model file must be imported here so its table is included in
# Base.metadata and Alembic's --autogenerate can detect schema changes.
from app.db.base import Base  # noqa: F401 — shared metadata
from app.models import affordability_log, bank_rate  # noqa: F401 — register tables

# Alembic Config object (wraps alembic.ini)
config = context.config

# Configure Python logging from the ini file's [loggers] section
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Point Alembic at our models' metadata for --autogenerate support
target_metadata = Base.metadata


def get_url() -> str:
    """
    Prefer DATABASE_URL env var over alembic.ini sqlalchemy.url.
    This keeps credentials out of version control.
    """
    url = os.environ.get("DATABASE_URL", config.get_main_option("sqlalchemy.url"))
    if not url:
        raise RuntimeError(
            "DATABASE_URL environment variable is not set. "
            "Export it before running Alembic commands."
        )
    return url


def run_migrations_offline() -> None:
    """
    Run migrations in 'offline' mode — generates SQL without a live DB.
    Useful for DBA review or generating migration scripts.
    """
    url = get_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """
    Run migrations in 'online' mode against a live database connection.
    """
    cfg = config.get_section(config.config_ini_section, {})
    cfg["sqlalchemy.url"] = get_url()

    connectable = engine_from_config(
        cfg,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,  # single-use connection during migration
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
