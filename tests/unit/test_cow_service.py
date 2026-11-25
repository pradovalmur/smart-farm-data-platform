"""Unit tests for cow business operations."""

from datetime import UTC, date, datetime
from typing import cast
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from smart_farm.core.exceptions import (
    CowConflictError,
    CowNotFoundError,
)
from smart_farm.models import Cow, Measurement
from smart_farm.repositories import (
    CowRepository,
    MeasurementRepository,
)
from smart_farm.schemas import CowCreate
from smart_farm.services import CowService


@pytest.fixture
def session() -> MagicMock:
    return MagicMock(spec=Session)


@pytest.fixture
def service(session: MagicMock) -> CowService:
    service = CowService(session)
    service.repository = MagicMock(spec=CowRepository)
    service.measurement_repository = MagicMock(spec=MeasurementRepository)
    return service


@pytest.fixture
def cow() -> Cow:
    return Cow(
        id=uuid4(),
        name="Bella",
        birthdate=date(2020, 1, 1),
    )


def test_register_new_cow(
    service: CowService,
    session: MagicMock,
    cow: Cow,
) -> None:
    cast(MagicMock, service.repository.create_if_absent).return_value = cow

    result = service.register(
        cow.id,
        CowCreate(name=cow.name, birthdate=cow.birthdate),
    )

    assert result is cow
    session.commit.assert_called_once()
    session.rollback.assert_not_called()


def test_register_existing_identical_cow(
    service: CowService,
    session: MagicMock,
    cow: Cow,
) -> None:
    cast(MagicMock, service.repository.create_if_absent).return_value = None
    cast(MagicMock, service.repository.get_by_id).return_value = cow

    result = service.register(
        cow.id,
        CowCreate(name=cow.name, birthdate=cow.birthdate),
    )

    assert result is cow
    session.commit.assert_called_once()
    session.rollback.assert_not_called()


@pytest.mark.parametrize("different_field", ["name", "birthdate"])
def test_register_conflicting_cow(
    service: CowService,
    session: MagicMock,
    cow: Cow,
    different_field: str,
) -> None:
    cast(MagicMock, service.repository.create_if_absent).return_value = None
    cast(MagicMock, service.repository.get_by_id).return_value = cow

    data = CowCreate(
        name="Different" if different_field == "name" else cow.name,
        birthdate=(
            date(2019, 1, 1) if different_field == "birthdate" else cow.birthdate
        ),
    )

    with pytest.raises(CowConflictError):
        service.register(cow.id, data)

    session.rollback.assert_called_once()
    session.commit.assert_not_called()


def test_register_database_failure(
    service: CowService,
    session: MagicMock,
    cow: Cow,
) -> None:
    cast(MagicMock, service.repository.create_if_absent).side_effect = RuntimeError(
        "Database failure"
    )

    with pytest.raises(RuntimeError, match="Database failure"):
        service.register(
            cow.id,
            CowCreate(name=cow.name, birthdate=cow.birthdate),
        )

    session.rollback.assert_called_once()
    session.commit.assert_not_called()


def test_get_existing_cow(
    service: CowService,
    cow: Cow,
) -> None:
    cast(MagicMock, service.repository.get_by_id).return_value = cow

    assert service.get_by_id(cow.id) is cow


def test_get_missing_cow(service: CowService) -> None:
    cast(MagicMock, service.repository.get_by_id).return_value = None

    with pytest.raises(CowNotFoundError):
        service.get_by_id(uuid4())


def test_get_latest_measurement(
    service: CowService,
    cow: Cow,
) -> None:
    measurement = Measurement(
        id=1,
        cow_id=cow.id,
        sensor_id=uuid4(),
        measured_at=datetime(2024, 7, 10, tzinfo=UTC),
        value=450.5,
    )

    cast(MagicMock, service.repository.get_by_id).return_value = cow
    cast(
        MagicMock, service.measurement_repository.get_latest_by_cow
    ).return_value = measurement

    assert service.get_latest_measurement(cow.id) is measurement


def test_cow_without_measurements(
    service: CowService,
    cow: Cow,
) -> None:
    cast(MagicMock, service.repository.get_by_id).return_value = cow
    cast(
        MagicMock, service.measurement_repository.get_latest_by_cow
    ).return_value = None

    assert service.get_latest_measurement(cow.id) is None


def test_latest_measurement_missing_cow(
    service: CowService,
) -> None:
    cast(MagicMock, service.repository.get_by_id).return_value = None

    with pytest.raises(CowNotFoundError):
        service.get_latest_measurement(uuid4())
