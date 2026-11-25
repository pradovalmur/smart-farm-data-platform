"""Unit tests for database repositories."""

from datetime import UTC, date, datetime
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.sql import ClauseElement

from smart_farm.models import Cow, Measurement, Sensor
from smart_farm.repositories import (
    CowRepository,
    MeasurementRepository,
    SensorRepository,
)


def compile_postgresql(statement: ClauseElement) -> str:
    """Compile a statement without connecting to PostgreSQL."""
    engine = create_engine("postgresql+psycopg://")

    try:
        return str(statement.compile(dialect=engine.dialect))
    finally:
        engine.dispose()


@pytest.fixture
def session() -> MagicMock:
    return MagicMock(spec=Session)


def test_cow_repository_get_by_id(session: MagicMock) -> None:
    cow_id = uuid4()
    cow = Cow(id=cow_id, name="Bella", birthdate=date(2020, 1, 1))

    session.get.return_value = cow

    repository = CowRepository(session)

    assert repository.get_by_id(cow_id) is cow

    session.get.assert_called_once_with(Cow, cow_id)


def test_cow_repository_not_found(session: MagicMock) -> None:
    session.get.return_value = None

    assert CowRepository(session).get_by_id(uuid4()) is None


@pytest.mark.parametrize("exists", [True, False])
def test_cow_repository_create(
    session: MagicMock,
    exists: bool,
) -> None:
    cow_id = uuid4()
    cow = Cow(id=cow_id, name="Bella", birthdate=date(2020, 1, 1))
    expected = None if exists else cow

    session.scalars.return_value.one_or_none.return_value = expected

    result = CowRepository(session).create_if_absent(
        cow_id=cow_id,
        name=cow.name,
        birthdate=cow.birthdate,
    )

    assert result is expected

    statement = session.scalars.call_args.args[0]
    sql = compile_postgresql(statement)

    assert "INSERT INTO cows" in sql
    assert "ON CONFLICT (id) DO NOTHING" in sql
    assert "RETURNING" in sql

    session.commit.assert_not_called()


def test_sensor_repository_get_by_id(session: MagicMock) -> None:
    sensor_id = uuid4()
    sensor = Sensor(id=sensor_id, unit="kg")

    session.get.return_value = sensor

    assert SensorRepository(session).get_by_id(sensor_id) is sensor

    session.get.assert_called_once_with(Sensor, sensor_id)


def test_sensor_repository_not_found(session: MagicMock) -> None:
    session.get.return_value = None

    assert SensorRepository(session).get_by_id(uuid4()) is None


@pytest.mark.parametrize("exists", [True, False])
def test_sensor_repository_create(
    session: MagicMock,
    exists: bool,
) -> None:
    sensor_id = uuid4()
    sensor = Sensor(id=sensor_id, unit="kg")
    expected = None if exists else sensor

    session.scalars.return_value.one_or_none.return_value = expected

    result = SensorRepository(session).create_if_absent(
        sensor_id=sensor_id,
        unit="kg",
    )

    assert result is expected

    statement = session.scalars.call_args.args[0]
    sql = compile_postgresql(statement)

    assert "INSERT INTO sensors" in sql
    assert "ON CONFLICT (id) DO NOTHING" in sql
    assert "RETURNING" in sql

    session.commit.assert_not_called()


@pytest.fixture
def measurement() -> Measurement:
    return Measurement(
        id=1,
        cow_id=uuid4(),
        sensor_id=uuid4(),
        measured_at=datetime(2024, 7, 10, 12, tzinfo=UTC),
        value=450.5,
        ingested_at=datetime(2024, 7, 10, 13, tzinfo=UTC),
    )


def test_measurement_repository_get_by_id(
    session: MagicMock,
    measurement: Measurement,
) -> None:
    session.get.return_value = measurement

    result = MeasurementRepository(session).get_by_id(measurement.id)

    assert result is measurement

    session.get.assert_called_once_with(Measurement, measurement.id)


def test_measurement_repository_not_found(
    session: MagicMock,
) -> None:
    session.get.return_value = None

    assert MeasurementRepository(session).get_by_id(1) is None


@pytest.mark.parametrize("exists", [True, False])
def test_measurement_repository_natural_key(
    session: MagicMock,
    measurement: Measurement,
    exists: bool,
) -> None:
    expected = measurement if exists else None
    session.scalars.return_value.one_or_none.return_value = expected

    result = MeasurementRepository(session).get_by_natural_key(
        cow_id=measurement.cow_id,
        sensor_id=measurement.sensor_id,
        measured_at=measurement.measured_at,
    )

    assert result is expected

    statement = session.scalars.call_args.args[0]
    sql = str(statement)

    assert "measurements.cow_id =" in sql
    assert "measurements.sensor_id =" in sql
    assert "measurements.measured_at =" in sql


@pytest.mark.parametrize("exists", [True, False])
def test_measurement_repository_latest(
    session: MagicMock,
    measurement: Measurement,
    exists: bool,
) -> None:
    expected = measurement if exists else None
    session.scalars.return_value.one_or_none.return_value = expected

    result = MeasurementRepository(session).get_latest_by_cow(measurement.cow_id)

    assert result is expected

    statement = session.scalars.call_args.args[0]
    sql = str(statement)

    assert "measurements.cow_id =" in sql
    assert "measurements.measured_at DESC" in sql
    assert "measurements.id DESC" in sql
    assert "LIMIT" in sql


@pytest.mark.parametrize("exists", [True, False])
def test_measurement_repository_create(
    session: MagicMock,
    measurement: Measurement,
    exists: bool,
) -> None:
    expected = None if exists else measurement

    session.scalars.return_value.one_or_none.return_value = expected

    result = MeasurementRepository(session).create_if_absent(
        cow_id=measurement.cow_id,
        sensor_id=measurement.sensor_id,
        measured_at=measurement.measured_at,
        value=measurement.value,
    )

    assert result is expected

    statement = session.scalars.call_args.args[0]
    sql = compile_postgresql(statement)

    assert "INSERT INTO measurements" in sql
    assert "ON CONFLICT ON CONSTRAINT" in sql
    assert "uq_measurements_sensor_cow_timestamp" in sql
    assert "DO NOTHING" in sql
    assert "RETURNING" in sql

    session.commit.assert_not_called()
    session.rollback.assert_not_called()
