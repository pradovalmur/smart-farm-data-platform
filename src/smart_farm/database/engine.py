"""SQLAlchemy engine configuration."""

from functools import lru_cache

from sqlalchemy import URL, Engine, create_engine

from smart_farm.core.config import (
    DatabaseSettings,
    get_database_settings,
)


def build_database_url(settings: DatabaseSettings) -> URL:
    """Build a PostgreSQL connection URL."""
    return URL.create(
        drivername="postgresql+psycopg",
        username=settings.postgres_user,
        password=settings.postgres_password.get_secret_value(),
        host=settings.postgres_host,
        port=settings.postgres_port,
        database=settings.postgres_db,
    )


def create_database_engine(settings: DatabaseSettings) -> Engine:
    """Create a configured SQLAlchemy engine."""
    return create_engine(
        build_database_url(settings),
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        pool_timeout=settings.db_pool_timeout,
        pool_recycle=settings.db_pool_recycle,
        pool_pre_ping=True,
        connect_args={
            "connect_timeout": settings.db_connect_timeout,
        },
        echo=False,
        hide_parameters=True,
    )


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """Return the shared database engine."""
    return create_database_engine(get_database_settings())
