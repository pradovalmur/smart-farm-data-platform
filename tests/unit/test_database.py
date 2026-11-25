"""Database engine and session tests."""

from pathlib import Path
from unittest.mock import MagicMock

import pytest
from sqlalchemy.orm import Session
from sqlalchemy.pool import QueuePool

from smart_farm.core.config import DatabaseSettings
from smart_farm.database.engine import (
    build_database_url,
    create_database_engine,
)
from smart_farm.database.session import get_db_session


@pytest.fixture
def database_settings(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> DatabaseSettings:
    """Provide isolated database configuration."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("POSTGRES_HOST", "postgres")
    monkeypatch.setenv("POSTGRES_PORT", "5432")
    monkeypatch.setenv("POSTGRES_DB", "smart_farm")
    monkeypatch.setenv("POSTGRES_USER", "test_user")
    monkeypatch.setenv("POSTGRES_PASSWORD", "test@password:/")
    monkeypatch.setenv("DB_POOL_SIZE", "5")
    monkeypatch.setenv("DB_MAX_OVERFLOW", "10")
    monkeypatch.setenv("DB_POOL_TIMEOUT", "30")
    monkeypatch.setenv("DB_POOL_RECYCLE", "1800")
    monkeypatch.setenv("DB_CONNECT_TIMEOUT", "5")

    return DatabaseSettings.model_validate({})


@pytest.mark.unit
def test_build_database_url(
    database_settings: DatabaseSettings,
) -> None:
    url = build_database_url(database_settings)

    assert url.drivername == "postgresql+psycopg"
    assert url.host == "postgres"
    assert url.port == 5432
    assert url.database == "smart_farm"
    assert url.username == "test_user"
    assert url.password == database_settings.postgres_password.get_secret_value()


@pytest.mark.unit
def test_database_url_hides_password(
    database_settings: DatabaseSettings,
) -> None:
    url = build_database_url(database_settings)

    assert "test@password" not in str(url)
    assert "***" in str(url)


@pytest.mark.unit
def test_create_database_engine(
    database_settings: DatabaseSettings,
) -> None:
    engine = create_database_engine(database_settings)

    try:
        assert engine.dialect.name == "postgresql"
        assert engine.dialect.driver == "psycopg"
        assert isinstance(engine.pool, QueuePool)
        assert engine.pool.size() == 5
        assert engine.pool.timeout() == 30
        assert engine.pool.checkedout() == 0
        assert engine.echo is False
        assert engine.hide_parameters is True
    finally:
        engine.dispose()


@pytest.mark.unit
def test_session_lifecycle(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = MagicMock(spec=Session)
    session.__enter__.return_value = session

    factory = MagicMock(return_value=session)

    monkeypatch.setattr(
        "smart_farm.database.session.get_session_factory",
        lambda: factory,
    )

    dependency = get_db_session()

    assert next(dependency) is session

    with pytest.raises(StopIteration):
        next(dependency)

    session.__exit__.assert_called_once()
    session.commit.assert_not_called()
    session.rollback.assert_not_called()


@pytest.mark.unit
def test_session_rollback_on_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = MagicMock(spec=Session)
    session.__enter__.return_value = session

    factory = MagicMock(return_value=session)

    monkeypatch.setattr(
        "smart_farm.database.session.get_session_factory",
        lambda: factory,
    )

    dependency = get_db_session()

    assert next(dependency) is session

    with pytest.raises(RuntimeError, match="Database error"):
        dependency.throw(RuntimeError("Database error"))

    session.rollback.assert_called_once()
    session.__exit__.assert_called_once()
    session.commit.assert_not_called()


@pytest.mark.unit
def test_cached_engine(
    database_settings: DatabaseSettings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from smart_farm.database.engine import get_engine

    monkeypatch.setattr(
        "smart_farm.database.engine.get_database_settings",
        lambda: database_settings,
    )

    get_engine.cache_clear()
    engine = get_engine()

    try:
        assert get_engine() is engine
    finally:
        engine.dispose()
        get_engine.cache_clear()


@pytest.mark.unit
def test_session_factory(
    database_settings: DatabaseSettings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from smart_farm.database.session import get_session_factory

    engine = create_database_engine(database_settings)

    monkeypatch.setattr(
        "smart_farm.database.session.get_engine",
        lambda: engine,
    )

    get_session_factory.cache_clear()

    try:
        factory = get_session_factory()

        assert get_session_factory() is factory

        with factory() as first, factory() as second:
            assert first is not second
            assert first.bind is engine
            assert first.autoflush is False
            assert first.expire_on_commit is False
    finally:
        get_session_factory.cache_clear()
        engine.dispose()


@pytest.mark.unit
def test_database_dependency() -> None:
    from typing import get_args

    from smart_farm.api.dependencies import DatabaseSession

    session_type, dependency = get_args(DatabaseSession)

    assert session_type is Session
    assert dependency.dependency is get_db_session
