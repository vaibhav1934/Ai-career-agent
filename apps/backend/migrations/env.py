import sys
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from sqlalchemy import create_engine, pool

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from core.config import get_settings
from core.models import Base
from job_catalog import models as job_catalog_models
from job_matches import models as job_match_models

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

database = get_settings().database
database_url = database.sqlalchemy_url

target_metadata = Base.metadata
if job_catalog_models.JobSource.metadata is not target_metadata:
    raise RuntimeError("Catalog models are not registered with shared metadata")
if job_match_models.JobMatchRun.metadata is not target_metadata:
    raise RuntimeError("Match models are not registered with shared metadata")


def run_migrations_offline() -> None:
    context.configure(
        url=database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = create_engine(
        database_url,
        poolclass=pool.NullPool,
        connect_args={"connect_timeout": database.connect_timeout_seconds},
    )
    try:
        with connectable.connect() as connection:
            context.configure(connection=connection, target_metadata=target_metadata)
            with context.begin_transaction():
                context.run_migrations()
    finally:
        connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
