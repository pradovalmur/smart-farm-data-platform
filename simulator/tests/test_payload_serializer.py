"""Unit tests for sensor payload serialization."""

import json
from datetime import UTC, date, datetime
from uuid import UUID

import pytest

from smart_farm_simulator.datasets.reader import DatasetRecord
from smart_farm_simulator.serialization.serializer import (
    PayloadSerializationError,
    serialize_cow,
    serialize_measurement,
    serialize_sensor,
)

COW_ID = "3321b86f-3afb-4971-a773-3ae7c62bafec"
SENSOR_ID = "77a60975-bbd5-481f-b509-98480b70c9fd"


@pytest.fixture
def cow_record() -> DatasetRecord:
    """Return a valid source cow record."""
    return {
        "id": COW_ID,
        "name": "Bella",
        "birthdate": date(2020, 1, 9),
    }


@pytest.fixture
def sensor_record() -> DatasetRecord:
    """Return a valid source sensor record."""
    return {
        "id": SENSOR_ID,
        "unit": "kg",
    }


@pytest.fixture
def measurement_record() -> DatasetRecord:
    """Return a valid source measurement record."""
    return {
        "cow_id": COW_ID,
        "sensor_id": SENSOR_ID,
        "timestamp": 1720605600.0,
        "value": 549.95,
    }


@pytest.mark.unit
def test_serialize_cow(cow_record: DatasetRecord) -> None:
    result = serialize_cow(cow_record)

    assert result.cow_id == COW_ID
    assert result.payload == {
        "name": "Bella",
        "birthdate": "2020-01-09",
    }


@pytest.mark.unit
def test_serialize_sensor(sensor_record: DatasetRecord) -> None:
    result = serialize_sensor(sensor_record)

    assert result.sensor_id == SENSOR_ID
    assert result.payload == {"unit": "kg"}


@pytest.mark.unit
def test_serialize_measurement(
    measurement_record: DatasetRecord,
) -> None:
    payload = serialize_measurement(measurement_record)

    assert payload == {
        "cow_id": COW_ID,
        "sensor_id": SENSOR_ID,
        "measured_at": "2024-07-10T10:00:00+00:00",
        "value": 549.95,
    }


@pytest.mark.unit
def test_uuid_normalization(
    cow_record: DatasetRecord,
) -> None:
    cow_record["id"] = COW_ID.upper()

    result = serialize_cow(cow_record)

    assert result.cow_id == str(UUID(COW_ID))


@pytest.mark.unit
def test_timestamp_microsecond_precision(
    measurement_record: DatasetRecord,
) -> None:
    measurement_record["timestamp"] = 1720605600.123456

    result = serialize_measurement(measurement_record)

    assert result["measured_at"] == ("2024-07-10T10:00:00.123456+00:00")


@pytest.mark.unit
def test_integer_timestamp(
    measurement_record: DatasetRecord,
) -> None:
    measurement_record["timestamp"] = 1720605600

    result = serialize_measurement(measurement_record)

    assert result["measured_at"] == ("2024-07-10T10:00:00+00:00")


@pytest.mark.unit
@pytest.mark.parametrize(
    "value",
    [450.5, 0.0, -10.0, None, 100],
)
def test_preserve_measurement_values(
    measurement_record: DatasetRecord,
    value: float | int | None,
) -> None:
    measurement_record["value"] = value

    result = serialize_measurement(measurement_record)

    assert result["value"] == value

    json.dumps(result, allow_nan=False)


@pytest.mark.unit
@pytest.mark.parametrize("unit", ["kg", "L", "invalid"])
def test_preserve_sensor_unit(
    sensor_record: DatasetRecord,
    unit: str,
) -> None:
    sensor_record["unit"] = unit

    result = serialize_sensor(sensor_record)

    assert result.payload["unit"] == unit


@pytest.mark.unit
def test_preserve_empty_cow_name(
    cow_record: DatasetRecord,
) -> None:
    cow_record["name"] = ""

    result = serialize_cow(cow_record)

    assert result.payload["name"] == ""


@pytest.mark.unit
def test_preserve_future_birthdate(
    cow_record: DatasetRecord,
) -> None:
    cow_record["birthdate"] = date(2099, 1, 1)

    result = serialize_cow(cow_record)

    assert result.payload["birthdate"] == "2099-01-01"


@pytest.mark.unit
def test_missing_required_field(
    cow_record: DatasetRecord,
) -> None:
    del cow_record["name"]

    with pytest.raises(
        PayloadSerializationError,
        match="Missing required field: name",
    ):
        serialize_cow(cow_record)


@pytest.mark.unit
@pytest.mark.parametrize("value", [None, 123, True])
def test_invalid_string(
    cow_record: DatasetRecord,
    value: object,
) -> None:
    cow_record["name"] = value

    with pytest.raises(
        PayloadSerializationError,
        match="Expected string for field: name",
    ):
        serialize_cow(cow_record)


@pytest.mark.unit
@pytest.mark.parametrize("value", ["invalid", ""])
def test_invalid_uuid(
    cow_record: DatasetRecord,
    value: str,
) -> None:
    cow_record["id"] = value

    with pytest.raises(
        PayloadSerializationError,
        match="Invalid UUID for field: id",
    ):
        serialize_cow(cow_record)


@pytest.mark.unit
@pytest.mark.parametrize(
    "value",
    [
        None,
        "2020-01-09",
        datetime(2020, 1, 9, tzinfo=UTC),
        123,
    ],
)
def test_invalid_birthdate(
    cow_record: DatasetRecord,
    value: object,
) -> None:
    cow_record["birthdate"] = value

    with pytest.raises(
        PayloadSerializationError,
        match="Expected date for field: birthdate",
    ):
        serialize_cow(cow_record)


@pytest.mark.unit
@pytest.mark.parametrize("value", [None, "invalid", True])
def test_invalid_timestamp_type(
    measurement_record: DatasetRecord,
    value: object,
) -> None:
    measurement_record["timestamp"] = value

    with pytest.raises(
        PayloadSerializationError,
        match="Expected numeric Unix timestamp",
    ):
        serialize_measurement(measurement_record)


@pytest.mark.unit
@pytest.mark.parametrize(
    "value",
    [float("nan"), float("inf"), float("-inf")],
)
def test_non_finite_timestamp(
    measurement_record: DatasetRecord,
    value: float,
) -> None:
    measurement_record["timestamp"] = value

    with pytest.raises(
        PayloadSerializationError,
        match="Timestamp must be finite",
    ):
        serialize_measurement(measurement_record)


@pytest.mark.unit
@pytest.mark.parametrize("value", [1e30, -1e30])
def test_timestamp_outside_supported_range(
    measurement_record: DatasetRecord,
    value: float,
) -> None:
    measurement_record["timestamp"] = value

    with pytest.raises(
        PayloadSerializationError,
        match="Unix timestamp is outside the supported range",
    ):
        serialize_measurement(measurement_record)


@pytest.mark.unit
@pytest.mark.parametrize("value", ["450.5", True, False])
def test_invalid_measurement_type(
    measurement_record: DatasetRecord,
    value: object,
) -> None:
    measurement_record["value"] = value

    with pytest.raises(
        PayloadSerializationError,
        match="Expected numeric or null measurement value",
    ):
        serialize_measurement(measurement_record)


@pytest.mark.unit
@pytest.mark.parametrize(
    "value",
    [float("nan"), float("inf"), float("-inf")],
)
def test_non_finite_measurement(
    measurement_record: DatasetRecord,
    value: float,
) -> None:
    measurement_record["value"] = value

    with pytest.raises(
        PayloadSerializationError,
        match="Non-finite measurement",
    ):
        serialize_measurement(measurement_record)


@pytest.mark.unit
def test_source_record_is_not_modified(
    measurement_record: DatasetRecord,
) -> None:
    original = measurement_record.copy()

    serialize_measurement(measurement_record)

    assert measurement_record == original


@pytest.mark.unit
def test_ignore_additional_fields(
    measurement_record: DatasetRecord,
) -> None:
    measurement_record["__index_level_0__"] = 123

    result = serialize_measurement(measurement_record)

    assert "__index_level_0__" not in result
    assert "timestamp" not in result
    assert len(result) == 4


@pytest.mark.unit
def test_json_compatibility(
    cow_record: DatasetRecord,
    sensor_record: DatasetRecord,
    measurement_record: DatasetRecord,
) -> None:
    payloads = [
        serialize_cow(cow_record).payload,
        serialize_sensor(sensor_record).payload,
        serialize_measurement(measurement_record),
    ]

    for payload in payloads:
        encoded = json.dumps(payload, allow_nan=False)

        assert json.loads(encoded) == payload
