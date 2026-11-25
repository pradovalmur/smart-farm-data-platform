"""Unit tests for measurement schemas."""

from datetime import UTC, datetime, timedelta, timezone
from uuid import uuid4

import pytest
from pydantic import ValidationError

from smart_farm.models import Measurement
from smart_farm.schemas import (
    MeasurementCreate,
    MeasurementResponse,
)


@pytest.fixture
def valid_payload() -> dict[str, object]:
    """Return a valid measurement payload."""
    return {
        "cow_id": str(uuid4()),
        "sensor_id": str(uuid4()),
        "measured_at": "2024-07-10T12:00:00Z",
        "value": 450.5,
    }


def test_valid_measurement(
    valid_payload: dict[str, object],
) -> None:
    measurement = MeasurementCreate.model_validate(valid_payload)

    assert measurement.value == 450.5
    assert measurement.measured_at.tzinfo == UTC


@pytest.mark.parametrize("value", [0, 0.0, 10, 450.5])
def test_valid_measurement_values(
    valid_payload: dict[str, object],
    value: float,
) -> None:
    valid_payload["value"] = value

    measurement = MeasurementCreate.model_validate(valid_payload)

    assert measurement.value == value


@pytest.mark.parametrize(
    "value",
    [
        -1,
        -0.1,
        None,
        float("nan"),
        float("inf"),
        float("-inf"),
        "450.5",
        True,
        False,
    ],
)
def test_invalid_measurement_values(
    valid_payload: dict[str, object],
    value: object,
) -> None:
    valid_payload["value"] = value

    with pytest.raises(ValidationError):
        MeasurementCreate.model_validate(valid_payload)


@pytest.mark.parametrize("field", ["cow_id", "sensor_id"])
def test_invalid_uuid(
    valid_payload: dict[str, object],
    field: str,
) -> None:
    valid_payload[field] = "invalid-uuid"

    with pytest.raises(ValidationError):
        MeasurementCreate.model_validate(valid_payload)


@pytest.mark.parametrize(
    "timestamp",
    [
        "invalid-timestamp",
        "2024-07-10T12:00:00",
        None,
    ],
)
def test_invalid_timestamp(
    valid_payload: dict[str, object],
    timestamp: object,
) -> None:
    valid_payload["measured_at"] = timestamp

    with pytest.raises(ValidationError):
        MeasurementCreate.model_validate(valid_payload)


def test_timestamp_normalization(
    valid_payload: dict[str, object],
) -> None:
    valid_payload["measured_at"] = datetime(
        2024,
        7,
        10,
        14,
        0,
        tzinfo=timezone(timedelta(hours=2)),
    )

    measurement = MeasurementCreate.model_validate(valid_payload)

    assert measurement.measured_at == datetime(2024, 7, 10, 12, 0, tzinfo=UTC)
    assert measurement.measured_at.tzinfo == UTC


@pytest.mark.parametrize(
    "field",
    ["cow_id", "sensor_id", "measured_at", "value"],
)
def test_missing_required_field(
    valid_payload: dict[str, object],
    field: str,
) -> None:
    del valid_payload[field]

    with pytest.raises(ValidationError):
        MeasurementCreate.model_validate(valid_payload)


def test_unknown_measurement_field(
    valid_payload: dict[str, object],
) -> None:
    valid_payload["unknown"] = "value"

    with pytest.raises(ValidationError):
        MeasurementCreate.model_validate(valid_payload)


def test_measurement_response_from_orm() -> None:
    measurement = Measurement(
        id=1,
        cow_id=uuid4(),
        sensor_id=uuid4(),
        measured_at=datetime(2024, 7, 10, 12, tzinfo=UTC),
        value=450.5,
        ingested_at=datetime(2024, 7, 10, 13, tzinfo=UTC),
    )

    response = MeasurementResponse.model_validate(measurement)

    assert response.id == measurement.id
    assert response.cow_id == measurement.cow_id
    assert response.sensor_id == measurement.sensor_id
    assert response.measured_at == measurement.measured_at
    assert response.value == measurement.value
    assert response.ingested_at == measurement.ingested_at
