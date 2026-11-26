"""Unit tests for sensor REST API endpoints."""

from collections.abc import AsyncIterator, Iterator
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.orm import Session

from smart_farm.api.main import app
from smart_farm.core.exceptions import (
    SensorConflictError,
    SensorNotFoundError,
)
from smart_farm.database.session import get_db_session
from smart_farm.models import Sensor
from smart_farm.services.results import RegistrationResult


@pytest.fixture
def sensor_service() -> Iterator[MagicMock]:
    with patch("smart_farm.api.routers.sensors.SensorService") as service:
        yield service.return_value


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
        app.dependency_overrides.pop(get_db_session, None)


@pytest.mark.parametrize("unit", ["kg", "L"])
@pytest.mark.parametrize(
    ("created", "expected_status"),
    [(True, 201), (False, 200)],
)
async def test_register_sensor(
    client: AsyncClient,
    sensor_service: MagicMock,
    unit: str,
    created: bool,
    expected_status: int,
) -> None:
    sensor = Sensor(id=uuid4(), unit=unit)

    sensor_service.register_with_result.return_value = RegistrationResult(
        entity=sensor, created=created
    )

    response = await client.post(
        f"/sensors/{sensor.id}",
        json={"unit": unit},
    )

    assert response.status_code == expected_status
    assert response.json() == {
        "id": str(sensor.id),
        "unit": unit,
    }

    sensor_service.register_with_result.assert_called_once()


async def test_register_conflicting_sensor(
    client: AsyncClient,
    sensor_service: MagicMock,
) -> None:
    sensor_service.register_with_result.side_effect = SensorConflictError(
        "Conflicting sensor"
    )

    response = await client.post(
        f"/sensors/{uuid4()}",
        json={"unit": "kg"},
    )

    assert response.status_code == 409
    assert response.json() == {"detail": "Conflicting sensor"}


@pytest.mark.parametrize(
    "payload",
    [
        {"unit": "ml"},
        {"unit": "KG"},
        {"unit": "l"},
        {"unit": ""},
        {"unit": None},
        {"unit": 123},
        {},
        {"unit": "kg", "unknown": True},
    ],
)
async def test_register_invalid_payload(
    client: AsyncClient,
    sensor_service: MagicMock,
    payload: dict[str, object],
) -> None:
    response = await client.post(
        f"/sensors/{uuid4()}",
        json=payload,
    )

    assert response.status_code == 422

    sensor_service.register_with_result.assert_not_called()


async def test_register_invalid_uuid(
    client: AsyncClient,
    sensor_service: MagicMock,
) -> None:
    response = await client.post(
        "/sensors/invalid-uuid",
        json={"unit": "kg"},
    )

    assert response.status_code == 422

    sensor_service.register_with_result.assert_not_called()


@pytest.mark.parametrize("unit", ["kg", "L"])
async def test_get_sensor(
    client: AsyncClient,
    sensor_service: MagicMock,
    unit: str,
) -> None:
    sensor = Sensor(id=uuid4(), unit=unit)

    sensor_service.get_by_id.return_value = sensor

    response = await client.get(f"/sensors/{sensor.id}")

    assert response.status_code == 200
    assert response.json() == {
        "id": str(sensor.id),
        "unit": unit,
    }

    sensor_service.get_by_id.assert_called_once_with(sensor.id)


async def test_get_missing_sensor(
    client: AsyncClient,
    sensor_service: MagicMock,
) -> None:
    sensor_service.get_by_id.side_effect = SensorNotFoundError("Sensor not found")

    response = await client.get(f"/sensors/{uuid4()}")

    assert response.status_code == 404
    assert response.json() == {"detail": "Sensor not found"}


async def test_get_invalid_uuid(
    client: AsyncClient,
    sensor_service: MagicMock,
) -> None:
    response = await client.get("/sensors/invalid-uuid")

    assert response.status_code == 422

    sensor_service.get_by_id.assert_not_called()
