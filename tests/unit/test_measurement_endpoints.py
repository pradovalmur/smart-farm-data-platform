"""Unit tests for measurement REST API endpoints."""

from collections.abc import AsyncIterator, Iterator
from datetime import UTC, datetime
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.orm import Session

from smart_farm.api.main import app
from smart_farm.core.exceptions import (
    CowNotFoundError,
    InvalidMeasurementError,
    MeasurementConflictError,
    SensorNotFoundError,
)
from smart_farm.database.session import get_db_session
from smart_farm.models import Measurement
from smart_farm.services.results import RegistrationResult


@pytest.fixture
def measurement_service() -> Iterator[MagicMock]:
    with patch("smart_farm.api.routers.measurements.MeasurementService") as service:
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


@pytest.fixture
def measurement_payload() -> dict[str, object]:
    return {
        "cow_id": str(uuid4()),
        "sensor_id": str(uuid4()),
        "measured_at": "2024-07-10T12:00:00Z",
        "value": 450.5,
    }


@pytest.mark.parametrize(
    ("created", "expected_status"),
    [(True, 201), (False, 200)],
)
async def test_register_measurement(
    client: AsyncClient,
    measurement_service: MagicMock,
    created: bool,
    expected_status: int,
) -> None:
    measurement = Measurement(
        id=1,
        cow_id=uuid4(),
        sensor_id=uuid4(),
        measured_at=datetime(2024, 7, 10, 12, 0, tzinfo=UTC),
        value=450.5,
        ingested_at=datetime(2026, 11, 26, 12, 0, tzinfo=UTC),
    )

    measurement_service.register_with_result.return_value = RegistrationResult(
        entity=measurement,
        created=created,
    )

    response = await client.post(
        "/measurements",
        json={
            "cow_id": str(measurement.cow_id),
            "sensor_id": str(measurement.sensor_id),
            "measured_at": "2024-07-10T12:00:00Z",
            "value": 450.5,
        },
    )

    assert response.status_code == expected_status
    assert response.json() == {
        "id": 1,
        "cow_id": str(measurement.cow_id),
        "sensor_id": str(measurement.sensor_id),
        "measured_at": "2024-07-10T12:00:00Z",
        "value": 450.5,
        "ingested_at": "2026-11-26T12:00:00Z",
    }

    measurement_service.register_with_result.assert_called_once()


@pytest.mark.parametrize(
    ("error", "expected_status"),
    [
        (CowNotFoundError("Cow not found"), 404),
        (SensorNotFoundError("Sensor not found"), 404),
        (MeasurementConflictError("Conflicting measurement"), 409),
        (InvalidMeasurementError("Invalid weight measurement"), 422),
    ],
)
async def test_measurement_domain_errors(
    client: AsyncClient,
    measurement_service: MagicMock,
    measurement_payload: dict[str, object],
    error: Exception,
    expected_status: int,
) -> None:
    measurement_service.register_with_result.side_effect = error

    response = await client.post(
        "/measurements",
        json=measurement_payload,
    )

    assert response.status_code == expected_status
    assert response.json() == {"detail": str(error)}


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("cow_id", "invalid-uuid"),
        ("sensor_id", "invalid-uuid"),
        ("measured_at", "invalid-timestamp"),
        ("measured_at", "2024-07-10T12:00:00"),
        ("value", -10),
        ("value", None),
        ("value", "450.5"),
        ("value", True),
        ("value", "NaN"),
        ("value", "Infinity"),
        ("unknown", "unexpected field"),
    ],
)
async def test_invalid_measurement_payload(
    client: AsyncClient,
    measurement_service: MagicMock,
    measurement_payload: dict[str, object],
    field: str,
    value: object,
) -> None:
    response = await client.post(
        "/measurements",
        json={**measurement_payload, field: value},
    )

    assert response.status_code == 422

    measurement_service.register_with_result.assert_not_called()


@pytest.mark.parametrize(
    "field",
    ["cow_id", "sensor_id", "measured_at", "value"],
)
async def test_missing_required_field(
    client: AsyncClient,
    measurement_service: MagicMock,
    measurement_payload: dict[str, object],
    field: str,
) -> None:
    measurement_payload.pop(field)

    response = await client.post(
        "/measurements",
        json=measurement_payload,
    )

    assert response.status_code == 422

    measurement_service.register_with_result.assert_not_called()


async def test_register_zero_milk_measurement(
    client: AsyncClient,
    measurement_service: MagicMock,
) -> None:
    measurement = Measurement(
        id=2,
        cow_id=uuid4(),
        sensor_id=uuid4(),
        measured_at=datetime(2024, 7, 10, 12, 0, tzinfo=UTC),
        value=0.0,
        ingested_at=datetime(2026, 11, 26, 12, 0, tzinfo=UTC),
    )

    measurement_service.register_with_result.return_value = RegistrationResult(
        entity=measurement,
        created=True,
    )

    response = await client.post(
        "/measurements",
        json={
            "cow_id": str(measurement.cow_id),
            "sensor_id": str(measurement.sensor_id),
            "measured_at": "2024-07-10T12:00:00Z",
            "value": 0,
        },
    )

    assert response.status_code == 201
    assert response.json()["value"] == 0.0
