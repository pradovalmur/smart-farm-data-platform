"""Convert source dataset records into HTTP request payloads."""

import math
from datetime import UTC, date, datetime
from uuid import UUID

from smart_farm_simulator.datasets.reader import DatasetRecord
from smart_farm_simulator.serialization.payloads import (
    CowRegistration,
    MeasurementPayload,
    SensorRegistration,
)


class PayloadSerializationError(Exception):
    """Raised when a source record cannot be serialized."""


def _get_field(
    record: DatasetRecord,
    field: str,
) -> object:
    """Retrieve a required source field."""
    if field not in record:
        raise PayloadSerializationError(f"Missing required field: {field}")

    return record[field]


def _serialize_string(
    record: DatasetRecord,
    field: str,
) -> str:
    """Serialize a source string."""
    value = _get_field(record, field)

    if not isinstance(value, str):
        raise PayloadSerializationError(f"Expected string for field: {field}")

    return value


def _serialize_uuid(
    record: DatasetRecord,
    field: str,
) -> str:
    """Serialize an identifier into its canonical UUID format."""
    value = _serialize_string(record, field)

    try:
        return str(UUID(value))
    except ValueError as exc:
        raise PayloadSerializationError(f"Invalid UUID for field: {field}") from exc


def _serialize_birthdate(
    record: DatasetRecord,
) -> str:
    """Serialize a source birthdate into ISO 8601."""
    value = _get_field(record, "birthdate")

    if isinstance(value, datetime) or not isinstance(value, date):
        raise PayloadSerializationError("Expected date for field: birthdate")

    return value.isoformat()


def _serialize_timestamp(
    record: DatasetRecord,
) -> str:
    """Convert Unix seconds into a UTC timestamp."""
    value = _get_field(record, "timestamp")

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise PayloadSerializationError("Expected numeric Unix timestamp")

    if not math.isfinite(value):
        raise PayloadSerializationError("Timestamp must be finite")

    try:
        return datetime.fromtimestamp(
            value,
            tz=UTC,
        ).isoformat()

    except (ValueError, OverflowError, OSError) as exc:
        raise PayloadSerializationError(
            "Unix timestamp is outside the supported range"
        ) from exc


def _serialize_measurement_value(
    record: DatasetRecord,
) -> float | None:
    """Preserve measurement values for API-side validation."""
    value = _get_field(record, "value")

    if value is None:
        return None

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise PayloadSerializationError("Expected numeric or null measurement value")

    if not math.isfinite(value):
        raise PayloadSerializationError(
            "Non-finite measurement cannot be represented in JSON"
        )

    return float(value)


def serialize_cow(
    record: DatasetRecord,
) -> CowRegistration:
    """Serialize a cow registration record."""
    return CowRegistration(
        cow_id=_serialize_uuid(record, "id"),
        payload={
            "name": _serialize_string(record, "name"),
            "birthdate": _serialize_birthdate(record),
        },
    )


def serialize_sensor(
    record: DatasetRecord,
) -> SensorRegistration:
    """Serialize a sensor registration record."""
    return SensorRegistration(
        sensor_id=_serialize_uuid(record, "id"),
        payload={
            "unit": _serialize_string(record, "unit"),
        },
    )


def serialize_measurement(
    record: DatasetRecord,
) -> MeasurementPayload:
    """Serialize a measurement ingestion record."""
    return {
        "cow_id": _serialize_uuid(record, "cow_id"),
        "sensor_id": _serialize_uuid(record, "sensor_id"),
        "measured_at": _serialize_timestamp(record),
        "value": _serialize_measurement_value(record),
    }
