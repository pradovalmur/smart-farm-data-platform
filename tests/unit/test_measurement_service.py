"""Unit tests for measurement business operations."""

from datetime import UTC, date, datetime
from typing import cast
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from smart_farm.core.exceptions import (
    CowNotFoundError,
    InvalidMeasurementError,
    MeasurementConflictError,
    SensorNotFoundError,
)
from smart_farm.models import Cow, Measurement, Sensor
from smart_farm.repositories import (
    CowRepository,
    MeasurementRepository,
    SensorRepository,
)
from smart_farm.schemas import MeasurementCreate
from smart_farm.services import MeasurementService


@pytest.fixture
def session() -> MagicMock:
    return MagicMock(spec=Session)


@pytest.fixture
def payload() -> MeasurementCreate:
    return MeasurementCreate(
        cow_id=uuid4(),
        sensor_id=uuid4(),
        measured_at=datetime(2024, 7, 10, 12, tzinfo=UTC),
        value=450.5,
    )


@pytest.fixture
def measurement(payload: MeasurementCreate) -> Measurement:
    return Measurement(
        id=1,
        cow_id=payload.cow_id,
        sensor_id=payload.sensor_id,
        measured_at=payload.measured_at,
        value=payload.value,
        ingested_at=datetime(2024, 7, 10, 13, tzinfo=UTC),
    )


@pytest.fixture
def service(
    session: MagicMock,
    payload: MeasurementCreate,
    measurement: Measurement,
) -> MeasurementService:
    service = MeasurementService(session)

    service.repository = MagicMock(spec=MeasurementRepository)
    service.cow_repository = MagicMock(spec=CowRepository)
    service.sensor_repository = MagicMock(spec=SensorRepository)

    cast(MagicMock, service.cow_repository.get_by_id).return_value = Cow(
        id=payload.cow_id,
        name="Bella",
        birthdate=date(2020, 1, 1),
    )

    cast(MagicMock, service.sensor_repository.get_by_id).return_value = Sensor(
        id=payload.sensor_id, unit="kg"
    )

    cast(MagicMock, service.repository.create_if_absent).return_value = measurement

    return service


def test_register_valid_measurement(
    service: MeasurementService,
    session: MagicMock,
    payload: MeasurementCreate,
    measurement: Measurement,
) -> None:
    assert service.register(payload) is measurement

    session.commit.assert_called_once()
    session.rollback.assert_not_called()


def test_missing_cow(
    service: MeasurementService,
    session: MagicMock,
    payload: MeasurementCreate,
) -> None:
    cast(MagicMock, service.cow_repository.get_by_id).return_value = None

    with pytest.raises(CowNotFoundError):
        service.register(payload)

    session.rollback.assert_called_once()
    session.commit.assert_not_called()


def test_missing_sensor(
    service: MeasurementService,
    session: MagicMock,
    payload: MeasurementCreate,
) -> None:
    cast(MagicMock, service.sensor_repository.get_by_id).return_value = None

    with pytest.raises(SensorNotFoundError):
        service.register(payload)

    session.rollback.assert_called_once()
    session.commit.assert_not_called()


def test_zero_weight_rejected(
    service: MeasurementService,
    session: MagicMock,
    payload: MeasurementCreate,
) -> None:
    payload.value = 0.0

    with pytest.raises(InvalidMeasurementError):
        service.register(payload)

    session.rollback.assert_called_once()
    session.commit.assert_not_called()


def test_zero_milk_accepted(
    service: MeasurementService,
    session: MagicMock,
    payload: MeasurementCreate,
    measurement: Measurement,
) -> None:
    payload.value = 0.0
    measurement.value = 0.0

    cast(MagicMock, service.sensor_repository.get_by_id).return_value = Sensor(
        id=payload.sensor_id, unit="L"
    )

    result = service.register(payload)

    assert result.value == 0.0
    session.commit.assert_called_once()
    session.rollback.assert_not_called()


def test_identical_duplicate_measurement(
    service: MeasurementService,
    session: MagicMock,
    payload: MeasurementCreate,
    measurement: Measurement,
) -> None:
    cast(MagicMock, service.repository.create_if_absent).return_value = None
    cast(MagicMock, service.repository.get_by_natural_key).return_value = measurement

    assert service.register(payload) is measurement

    session.commit.assert_called_once()
    session.rollback.assert_not_called()


def test_conflicting_duplicate_measurement(
    service: MeasurementService,
    session: MagicMock,
    payload: MeasurementCreate,
    measurement: Measurement,
) -> None:
    measurement.value = 500.0

    cast(MagicMock, service.repository.create_if_absent).return_value = None
    cast(MagicMock, service.repository.get_by_natural_key).return_value = measurement

    with pytest.raises(MeasurementConflictError):
        service.register(payload)

    session.rollback.assert_called_once()
    session.commit.assert_not_called()


def test_conflicting_measurement_not_retrieved(
    service: MeasurementService,
    session: MagicMock,
    payload: MeasurementCreate,
) -> None:
    cast(MagicMock, service.repository.create_if_absent).return_value = None
    cast(MagicMock, service.repository.get_by_natural_key).return_value = None

    with pytest.raises(
        RuntimeError,
        match="Conflicting measurement could not be retrieved",
    ):
        service.register(payload)

    session.rollback.assert_called_once()
    session.commit.assert_not_called()


def test_database_failure(
    service: MeasurementService,
    session: MagicMock,
    payload: MeasurementCreate,
) -> None:
    cast(MagicMock, service.repository.create_if_absent).side_effect = RuntimeError(
        "Database failure"
    )

    with pytest.raises(RuntimeError, match="Database failure"):
        service.register(payload)

    session.rollback.assert_called_once()
    session.commit.assert_not_called()


def test_commit_failure(
    service: MeasurementService,
    session: MagicMock,
    payload: MeasurementCreate,
) -> None:
    session.commit.side_effect = RuntimeError("Commit failed")

    with pytest.raises(RuntimeError, match="Commit failed"):
        service.register(payload)

    session.commit.assert_called_once()
    session.rollback.assert_called_once()


@pytest.mark.parametrize("created", [True, False])
def test_measurement_registration_result(
    service: MeasurementService,
    session: MagicMock,
    payload: MeasurementCreate,
    created: bool,
) -> None:
    measurement = Measurement(
        id=1,
        cow_id=payload.cow_id,
        sensor_id=payload.sensor_id,
        measured_at=payload.measured_at,
        value=payload.value,
        ingested_at=payload.measured_at,
    )

    cast(MagicMock, service.repository.create_if_absent).return_value = (
        measurement if created else None
    )

    cast(MagicMock, service.repository.get_by_natural_key).return_value = measurement

    result = service.register_with_result(payload)

    assert result.entity is measurement
    assert result.created is created

    session.commit.assert_called_once()
    session.rollback.assert_not_called()
