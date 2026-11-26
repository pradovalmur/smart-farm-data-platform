"""Unit tests for reference registration results."""

import pytest

from smart_farm_simulator.datasets.schemas import DatasetType
from smart_farm_simulator.ingestion.results import (
    ReferenceRegistrationResult,
    RegistrationResult,
)


@pytest.mark.unit
def test_empty_registration_result() -> None:
    result = RegistrationResult(dataset=DatasetType.COWS)

    assert result.total == 0
    assert result.successful == 0
    assert result.failed == 0
    assert result.attempts == 0
    assert result.retries == 0
    assert result.is_successful


@pytest.mark.unit
def test_successful_registration_result() -> None:
    result = RegistrationResult(
        dataset=DatasetType.COWS,
        total=128,
        created=100,
        existing=28,
        attempts=128,
    )

    assert result.successful == 128
    assert result.failed == 0
    assert result.is_successful


@pytest.mark.unit
def test_failed_registration_result() -> None:
    result = RegistrationResult(
        dataset=DatasetType.SENSORS,
        total=10,
        created=5,
        rejected=1,
        conflicts=1,
        serialization_errors=1,
        transport_errors=1,
        http_errors=1,
    )

    assert result.successful == 5
    assert result.failed == 5
    assert not result.is_successful


@pytest.mark.unit
def test_incomplete_registration_result() -> None:
    result = RegistrationResult(
        dataset=DatasetType.COWS,
        total=10,
        created=5,
    )

    assert result.failed == 0
    assert not result.is_successful


@pytest.mark.unit
def test_combined_successful_registration() -> None:
    result = ReferenceRegistrationResult(
        cows=RegistrationResult(
            dataset=DatasetType.COWS,
            total=128,
            created=128,
            attempts=130,
            retries=2,
        ),
        sensors=RegistrationResult(
            dataset=DatasetType.SENSORS,
            total=200,
            existing=200,
            attempts=203,
            retries=3,
        ),
    )

    assert result.total == 328
    assert result.successful == 328
    assert result.failed == 0
    assert result.retries == 5
    assert result.is_successful


@pytest.mark.unit
@pytest.mark.parametrize(
    ("cow_failed", "sensor_failed"),
    [(True, False), (False, True), (True, True)],
)
def test_combined_failed_registration(
    cow_failed: bool,
    sensor_failed: bool,
) -> None:
    result = ReferenceRegistrationResult(
        cows=RegistrationResult(
            dataset=DatasetType.COWS,
            total=1,
            created=int(not cow_failed),
            rejected=int(cow_failed),
        ),
        sensors=RegistrationResult(
            dataset=DatasetType.SENSORS,
            total=1,
            created=int(not sensor_failed),
            rejected=int(sensor_failed),
        ),
    )

    assert result.total == 2
    assert result.failed == int(cow_failed) + int(sensor_failed)
    assert result.successful + result.failed == result.total
    assert not result.is_successful
