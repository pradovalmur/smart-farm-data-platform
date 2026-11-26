"""Unit tests for measurement ingestion results."""

import pytest

from smart_farm_simulator.ingestion.results import (
    MeasurementIngestionResult,
)


@pytest.mark.unit
def test_empty_measurement_result() -> None:
    result = MeasurementIngestionResult()

    assert result.total == 0
    assert result.accepted == 0
    assert result.rejected == 0
    assert result.failed == 0
    assert result.accounted_for == 0
    assert result.is_successful


@pytest.mark.unit
def test_successful_measurement_result() -> None:
    result = MeasurementIngestionResult(
        total=1000,
        created=800,
        existing=176,
        rejected=24,
        attempts=1000,
    )

    assert result.accepted == 976
    assert result.rejected == 24
    assert result.failed == 0
    assert result.accounted_for == 1000
    assert result.is_successful


@pytest.mark.unit
def test_rejections_are_not_operational_failures() -> None:
    result = MeasurementIngestionResult(
        total=10,
        rejected=10,
        attempts=10,
    )

    assert result.accepted == 0
    assert result.failed == 0
    assert result.accounted_for == 10
    assert result.is_successful


@pytest.mark.unit
def test_measurement_failures() -> None:
    result = MeasurementIngestionResult(
        total=10,
        created=3,
        existing=1,
        rejected=1,
        conflicts=1,
        not_found=1,
        serialization_errors=1,
        transport_errors=1,
        http_errors=1,
    )

    assert result.accepted == 4
    assert result.failed == 5
    assert result.accounted_for == 10
    assert not result.is_successful


@pytest.mark.unit
def test_incomplete_measurement_result() -> None:
    result = MeasurementIngestionResult(
        total=10,
        created=5,
    )

    assert result.failed == 0
    assert result.accounted_for == 5
    assert not result.is_successful
