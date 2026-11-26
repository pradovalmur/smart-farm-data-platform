"""Unit tests for sensor business operations."""

from typing import cast
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from smart_farm.core.exceptions import (
    SensorConflictError,
    SensorNotFoundError,
)
from smart_farm.models import Sensor
from smart_farm.repositories import SensorRepository
from smart_farm.schemas import SensorCreate
from smart_farm.services import SensorService


@pytest.fixture
def session() -> MagicMock:
    return MagicMock(spec=Session)


@pytest.fixture
def service(session: MagicMock) -> SensorService:
    service = SensorService(session)
    service.repository = MagicMock(spec=SensorRepository)
    return service


@pytest.fixture
def sensor() -> Sensor:
    return Sensor(id=uuid4(), unit="kg")


def test_register_new_sensor(
    service: SensorService,
    session: MagicMock,
    sensor: Sensor,
) -> None:
    cast(MagicMock, service.repository.create_if_absent).return_value = sensor

    result = service.register(
        sensor.id,
        SensorCreate(unit="kg"),
    )

    assert result is sensor
    session.commit.assert_called_once()
    session.rollback.assert_not_called()


def test_register_existing_identical_sensor(
    service: SensorService,
    session: MagicMock,
    sensor: Sensor,
) -> None:
    cast(MagicMock, service.repository.create_if_absent).return_value = None
    cast(MagicMock, service.repository.get_by_id).return_value = sensor

    result = service.register(
        sensor.id,
        SensorCreate(unit="kg"),
    )

    assert result is sensor
    session.commit.assert_called_once()
    session.rollback.assert_not_called()


def test_register_conflicting_sensor(
    service: SensorService,
    session: MagicMock,
    sensor: Sensor,
) -> None:
    cast(MagicMock, service.repository.create_if_absent).return_value = None
    cast(MagicMock, service.repository.get_by_id).return_value = sensor

    with pytest.raises(SensorConflictError):
        service.register(sensor.id, SensorCreate(unit="L"))

    session.rollback.assert_called_once()
    session.commit.assert_not_called()


def test_register_database_failure(
    service: SensorService,
    session: MagicMock,
    sensor: Sensor,
) -> None:
    cast(MagicMock, service.repository.create_if_absent).side_effect = RuntimeError(
        "Database failure"
    )

    with pytest.raises(RuntimeError, match="Database failure"):
        service.register(sensor.id, SensorCreate(unit="kg"))

    session.rollback.assert_called_once()
    session.commit.assert_not_called()


def test_get_existing_sensor(
    service: SensorService,
    sensor: Sensor,
) -> None:
    cast(MagicMock, service.repository.get_by_id).return_value = sensor

    assert service.get_by_id(sensor.id) is sensor


def test_get_missing_sensor(service: SensorService) -> None:
    cast(MagicMock, service.repository.get_by_id).return_value = None

    with pytest.raises(SensorNotFoundError):
        service.get_by_id(uuid4())


@pytest.mark.parametrize("created", [True, False])
def test_registration_result(
    service: SensorService,
    session: MagicMock,
    sensor: Sensor,
    created: bool,
) -> None:
    cast(MagicMock, service.repository.create_if_absent).return_value = (
        sensor if created else None
    )

    cast(MagicMock, service.repository.get_by_id).return_value = sensor

    result = service.register_with_result(
        sensor.id,
        SensorCreate(unit="kg"),
    )

    assert result.entity is sensor
    assert result.created is created

    session.commit.assert_called_once()
    session.rollback.assert_not_called()
