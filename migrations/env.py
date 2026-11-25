"""Alembic migration environment."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

from smart_farm.core.config import get_database_settings
from smart_farm.database.base import Base
from smart_farm.database.engine import build_database_url
from smart_farm.models import Cow, Measurement, Sensor

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

REGISTERED_MODELS = (Cow, Sensor, Measurement)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Generate migration SQL without connecting to PostgreSQL."""
    settings = get_database_settings()

    context.configure(
        url=build_database_url(settings),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        compare_server_default=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Execute migrations against PostgreSQL."""
    settings = get_database_settings()

    engine = create_engine(
        build_database_url(settings),
        poolclass=NullPool,
        connect_args={
            "connect_timeout": settings.db_connect_timeout,
        },
        hide_parameters=True,
    )

    try:
        with engine.connect() as connection:
            context.configure(
                connection=connection,
                target_metadata=target_metadata,
                compare_type=True,
                compare_server_default=True,
            )

            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
