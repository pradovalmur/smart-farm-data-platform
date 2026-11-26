"""Unit tests for application health endpoints."""

from collections.abc import AsyncIterator
from unittest.mock import MagicMock

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from sqlalchemy.orm import Session

from smart_farm.api.main import app
from smart_farm.database.session import get_db_session


@pytest.fixture
def session() -> MagicMock:
    return MagicMock(spec=Session)


@pytest.fixture
async def client(
    session: MagicMock,
) -> AsyncIterator[AsyncClient]:
    app.dependency_overrides[get_db_session] = lambda: session

    try:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            yield client
    finally:
        app.dependency_overrides.pop(get_db_session, None)


async def test_readiness_database_available(
    client: AsyncClient,
    session: MagicMock,
) -> None:
    response = await client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "database": "available",
    }

    session.execute.assert_called_once()

    statement = session.execute.call_args.args[0]

    assert str(statement) == "SELECT 1"


@pytest.mark.parametrize(
    "error",
    [
        OperationalError(
            "SELECT 1",
            {},
            Exception("Connection refused"),
        ),
        SQLAlchemyError("Database unavailable"),
    ],
)
async def test_readiness_database_unavailable(
    client: AsyncClient,
    session: MagicMock,
    error: SQLAlchemyError,
) -> None:
    session.execute.side_effect = error

    response = await client.get("/health/ready")

    assert response.status_code == 503
    assert response.json() == {
        "status": "not_ready",
        "database": "unavailable",
    }

    session.execute.assert_called_once()


async def test_liveness_independent_of_database(
    client: AsyncClient,
    session: MagicMock,
) -> None:
    session.execute.side_effect = SQLAlchemyError("Database unavailable")

    response = await client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}

    session.execute.assert_not_called()


async def test_readiness_database_recovery(
    client: AsyncClient,
    session: MagicMock,
) -> None:
    session.execute.side_effect = [
        SQLAlchemyError("Database unavailable"),
        MagicMock(),
    ]

    unavailable = await client.get("/health/ready")

    assert unavailable.status_code == 503

    recovered = await client.get("/health/ready")

    assert recovered.status_code == 200
    assert recovered.json() == {
        "status": "ready",
        "database": "available",
    }

    assert session.execute.call_count == 2


async def test_readiness_does_not_expose_internal_errors(
    client: AsyncClient,
    session: MagicMock,
) -> None:
    session.execute.side_effect = SQLAlchemyError(
        "Internal database connection details"
    )

    response = await client.get("/health/ready")

    assert response.status_code == 503
    assert response.json() == {
        "status": "not_ready",
        "database": "unavailable",
    }

    assert "Internal database connection details" not in response.text
