"""Unit tests for cow REST API endpoints."""

from collections.abc import AsyncIterator, Iterator
from datetime import UTC, date, datetime
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.orm import Session

from smart_farm.api.main import app
from smart_farm.core.exceptions import (
    CowConflictError,
    CowNotFoundError,
)
from smart_farm.database.session import get_db_session
from smart_farm.models import Cow, Measurement, Sensor
from smart_farm.services.results import RegistrationResult


@pytest.fixture
def cow() -> Cow:
    return Cow(
        id=uuid4(),
        name="Bella",
        birthdate=date(2020, 1, 1),
    )


@pytest.fixture
def cow_service() -> Iterator[MagicMock]:
    with patch("smart_farm.api.routers.cows.CowService") as service:
        yield_mock = service.return_value
        yield yield_mock


@pytest.fixture
def sensor_service() -> Iterator[MagicMock]:
    with patch("smart_farm.api.routers.cows.SensorService") as service:
        yield_mock = service.return_value
        yield yield_mock


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    app.dependency_overrides[get_db_session] = lambda: MagicMock(spec=Session)

    try:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            yield client
    finally:
        app.dependency_overrides.clear()


@pytest.mark.parametrize(
    ("created", "expected_status"),
    [(True, 201), (False, 200)],
)
async def test_register_cow(
    client: AsyncClient,
    cow_service: MagicMock,
    cow: Cow,
    created: bool,
    expected_status: int,
) -> None:
    cow_service.register_with_result.return_value = RegistrationResult(
        entity=cow, created=created
    )

    response = await client.post(
        f"/cows/{cow.id}",
        json={
            "name": cow.name,
            "birthdate": cow.birthdate.isoformat(),
        },
    )

    assert response.status_code == expected_status
    assert response.json() == {
        "id": str(cow.id),
        "name": cow.name,
        "birthdate": cow.birthdate.isoformat(),
    }

    cow_service.register_with_result.assert_called_once()


async def test_register_conflicting_cow(
    client: AsyncClient,
    cow_service: MagicMock,
    cow: Cow,
) -> None:
    cow_service.register_with_result.side_effect = CowConflictError("Conflicting cow")

    response = await client.post(
        f"/cows/{cow.id}",
        json={
            "name": cow.name,
            "birthdate": cow.birthdate.isoformat(),
        },
    )

    assert response.status_code == 409
    assert response.json() == {"detail": "Conflicting cow"}


@pytest.mark.parametrize(
    "payload",
    [
        {"name": "", "birthdate": "2020-01-01"},
        {"name": "Bella", "birthdate": "invalid"},
        {"name": "Bella"},
        {"birthdate": "2020-01-01"},
        {
            "name": "Bella",
            "birthdate": "2020-01-01",
            "unknown": True,
        },
    ],
)
async def test_register_invalid_payload(
    client: AsyncClient,
    cow_service: MagicMock,
    payload: dict[str, object],
) -> None:
    response = await client.post(
        f"/cows/{uuid4()}",
        json=payload,
    )

    assert response.status_code == 422

    cow_service.register_with_result.assert_not_called()


async def test_register_invalid_uuid(
    client: AsyncClient,
    cow_service: MagicMock,
) -> None:
    response = await client.post(
        "/cows/invalid-uuid",
        json={
            "name": "Bella",
            "birthdate": "2020-01-01",
        },
    )

    assert response.status_code == 422

    cow_service.register_with_result.assert_not_called()


async def test_get_cow_without_measurements(
    client: AsyncClient,
    cow_service: MagicMock,
    cow: Cow,
) -> None:
    cow_service.get_by_id.return_value = cow
    cow_service.get_latest_measurement.return_value = None

    response = await client.get(f"/cows/{cow.id}")

    assert response.status_code == 200
    assert response.json() == {
        "id": str(cow.id),
        "name": cow.name,
        "birthdate": cow.birthdate.isoformat(),
        "latest_measurement": None,
    }


@pytest.mark.parametrize("unit", ["kg", "L"])
async def test_get_cow_with_latest_measurement(
    client: AsyncClient,
    cow_service: MagicMock,
    sensor_service: MagicMock,
    cow: Cow,
    unit: str,
) -> None:
    sensor = Sensor(id=uuid4(), unit=unit)

    measurement = Measurement(
        id=1,
        cow_id=cow.id,
        sensor_id=sensor.id,
        measured_at=datetime(2024, 7, 10, 12, tzinfo=UTC),
        value=450.5 if unit == "kg" else 15.5,
        ingested_at=datetime(2024, 7, 10, 13, tzinfo=UTC),
    )

    cow_service.get_by_id.return_value = cow
    cow_service.get_latest_measurement.return_value = measurement
    sensor_service.get_by_id.return_value = sensor

    response = await client.get(f"/cows/{cow.id}")

    assert response.status_code == 200

    latest = response.json()["latest_measurement"]

    assert latest == {
        "id": measurement.id,
        "cow_id": str(cow.id),
        "sensor_id": str(sensor.id),
        "measured_at": "2024-07-10T12:00:00Z",
        "ingested_at": "2024-07-10T13:00:00Z",
        "value": measurement.value,
        "unit": unit,
    }

    sensor_service.get_by_id.assert_called_once_with(sensor.id)


async def test_get_missing_cow(
    client: AsyncClient,
    cow_service: MagicMock,
) -> None:
    cow_service.get_by_id.side_effect = CowNotFoundError("Cow not found")

    response = await client.get(f"/cows/{uuid4()}")

    assert response.status_code == 404
    assert response.json() == {"detail": "Cow not found"}


async def test_get_invalid_uuid(
    client: AsyncClient,
    cow_service: MagicMock,
) -> None:
    response = await client.get("/cows/invalid-uuid")

    assert response.status_code == 422

    cow_service.get_by_id.assert_not_called()
