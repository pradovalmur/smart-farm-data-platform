"""Unit tests for structured ingestion metrics."""

from datetime import UTC, datetime, timedelta

import pytest

from smart_farm_simulator.datasets.schemas import DatasetType
from smart_farm_simulator.ingestion.results import (
    MeasurementIngestionResult,
    RegistrationResult,
)
from smart_farm_simulator.reporting.metrics import (
    IngestionReport,
    StageMetrics,
    percentage,
    throughput,
)


@pytest.mark.unit
@pytest.mark.parametrize(
    ("value", "total", "expected"),
    [
        (0, 0, 0.0),
        (0, 100, 0.0),
        (50, 100, 50.0),
        (100, 100, 100.0),
        (976, 1000, 97.6),
    ],
)
def test_percentage(
    value: int,
    total: int,
    expected: float,
) -> None:
    assert percentage(value, total) == pytest.approx(expected)


@pytest.mark.unit
@pytest.mark.parametrize(
    ("records", "duration", "expected"),
    [
        (100, 0.0, 0.0),
        (100, -1.0, 0.0),
        (0, 1.0, 0.0),
        (100, 2.0, 50.0),
    ],
)
def test_throughput(
    records: int,
    duration: float,
    expected: float,
) -> None:
    assert throughput(records, duration) == expected


@pytest.fixture
def cow_metrics() -> StageMetrics:
    return StageMetrics.from_registration(
        RegistrationResult(
            dataset=DatasetType.COWS,
            total=128,
            existing=128,
            attempts=128,
        ),
        expected=128,
        duration_seconds=1.0,
    )


@pytest.fixture
def sensor_metrics() -> StageMetrics:
    return StageMetrics.from_registration(
        RegistrationResult(
            dataset=DatasetType.SENSORS,
            total=200,
            created=200,
            attempts=202,
            retries=2,
        ),
        expected=200,
        duration_seconds=1.0,
    )


@pytest.fixture
def measurement_metrics() -> StageMetrics:
    return StageMetrics.from_measurements(
        MeasurementIngestionResult(
            total=1000,
            created=800,
            existing=176,
            rejected=24,
            attempts=1003,
            retries=3,
        ),
        expected=1000,
        duration_seconds=2.0,
    )


@pytest.fixture
def report(
    cow_metrics: StageMetrics,
    sensor_metrics: StageMetrics,
    measurement_metrics: StageMetrics,
) -> IngestionReport:
    started = datetime(2026, 11, 26, tzinfo=UTC)

    return IngestionReport(
        execution_id="test-execution",
        started_at=started,
        finished_at=started + timedelta(seconds=4),
        duration_seconds=4.0,
        cows=cow_metrics,
        sensors=sensor_metrics,
        measurements=measurement_metrics,
    )


@pytest.mark.unit
def test_registration_metrics(
    cow_metrics: StageMetrics,
) -> None:
    assert cow_metrics.dataset == DatasetType.COWS
    assert cow_metrics.processed == 128
    assert cow_metrics.accepted == 128
    assert cow_metrics.failed == 0
    assert cow_metrics.accounted_for == 128
    assert cow_metrics.acceptance_rate == 100.0
    assert cow_metrics.rejection_rate == 0.0
    assert cow_metrics.failure_rate == 0.0
    assert cow_metrics.completion_rate == 100.0
    assert cow_metrics.throughput == 128.0
    assert cow_metrics.is_successful


@pytest.mark.unit
def test_measurement_metrics(
    measurement_metrics: StageMetrics,
) -> None:
    assert measurement_metrics.dataset == DatasetType.MEASUREMENTS
    assert measurement_metrics.accepted == 976
    assert measurement_metrics.rejected == 24
    assert measurement_metrics.failed == 0
    assert measurement_metrics.accounted_for == 1000
    assert measurement_metrics.acceptance_rate == pytest.approx(97.6)
    assert measurement_metrics.rejection_rate == pytest.approx(2.4)
    assert measurement_metrics.failure_rate == 0.0
    assert measurement_metrics.completion_rate == 100.0
    assert measurement_metrics.throughput == 500.0
    assert measurement_metrics.is_successful


@pytest.mark.unit
def test_operational_failure_metrics() -> None:
    stage = StageMetrics.from_measurements(
        MeasurementIngestionResult(
            total=10,
            created=4,
            rejected=1,
            conflicts=1,
            not_found=1,
            serialization_errors=1,
            transport_errors=1,
            http_errors=1,
        ),
        expected=10,
        duration_seconds=1.0,
    )

    assert stage.failed == 5
    assert stage.failure_rate == 50.0
    assert stage.accounted_for == 10
    assert not stage.is_successful


@pytest.mark.unit
def test_incomplete_stage() -> None:
    stage = StageMetrics.from_measurements(
        MeasurementIngestionResult(
            total=5,
            created=5,
        ),
        expected=10,
        duration_seconds=1.0,
    )

    assert stage.completion_rate == 50.0
    assert not stage.is_successful


@pytest.mark.unit
def test_unaccounted_records() -> None:
    stage = StageMetrics.from_measurements(
        MeasurementIngestionResult(
            total=10,
            created=5,
        ),
        expected=10,
        duration_seconds=1.0,
    )

    assert stage.accounted_for == 5
    assert not stage.is_successful


@pytest.mark.unit
def test_reference_rejection_is_unsuccessful() -> None:
    stage = StageMetrics.from_registration(
        RegistrationResult(
            dataset=DatasetType.COWS,
            total=1,
            rejected=1,
        ),
        expected=1,
        duration_seconds=1.0,
    )

    assert stage.rejected == 1
    assert not stage.is_successful


@pytest.mark.unit
@pytest.mark.parametrize(
    ("processed", "expected_completion"),
    [(0, 100.0), (1, 0.0)],
)
def test_zero_expected_records(
    processed: int,
    expected_completion: float,
) -> None:
    stage = StageMetrics.from_measurements(
        MeasurementIngestionResult(
            total=processed,
            created=processed,
        ),
        expected=0,
        duration_seconds=1.0,
    )

    assert stage.completion_rate == expected_completion
    assert stage.is_successful == (processed == 0)


@pytest.mark.unit
def test_stage_dictionary(
    measurement_metrics: StageMetrics,
) -> None:
    data = measurement_metrics.to_dict()

    assert data["dataset"] == "measurements"
    assert data["processed"] == 1000
    assert data["accepted"] == 976
    assert data["rejected"] == 24
    assert data["failed"] == 0
    assert data["throughput"] == 500.0
    assert data["is_successful"] is True


@pytest.mark.unit
def test_consolidated_report(
    report: IngestionReport,
) -> None:
    assert len(report.stages) == 3
    assert report.total_processed == 1328
    assert report.total_accepted == 1304
    assert report.total_rejected == 24
    assert report.total_failed == 0
    assert report.total_attempts == 1333
    assert report.total_retries == 5
    assert report.throughput == 332.0
    assert report.is_successful
    assert report.status == "completed"


@pytest.mark.unit
def test_report_dictionary(
    report: IngestionReport,
) -> None:
    data = report.to_dict()

    assert data["execution_id"] == "test-execution"
    assert data["status"] == "completed"
    assert data["duration_seconds"] == 4.0
    assert data["started_at"] == "2026-11-26T00:00:00+00:00"

    assert data["summary"] == {
        "processed": 1328,
        "accepted": 1304,
        "rejected": 24,
        "failed": 0,
        "attempts": 1333,
        "retries": 5,
        "throughput": 332.0,
    }


@pytest.mark.unit
def test_measurement_stage_skipped(
    cow_metrics: StageMetrics,
    sensor_metrics: StageMetrics,
) -> None:
    now = datetime.now(UTC)

    report = IngestionReport(
        execution_id="skipped-execution",
        started_at=now,
        finished_at=now,
        duration_seconds=0.0,
        cows=cow_metrics,
        sensors=sensor_metrics,
        measurements=None,
    )

    assert len(report.stages) == 2
    assert report.total_processed == 328
    assert report.status == "failed"
    assert not report.is_successful

    assert report.to_dict()["stages"] == {
        "cows": cow_metrics.to_dict(),
        "sensors": sensor_metrics.to_dict(),
        "measurements": None,
    }


@pytest.mark.unit
def test_failed_measurement_report(
    cow_metrics: StageMetrics,
    sensor_metrics: StageMetrics,
) -> None:
    now = datetime.now(UTC)

    measurements = StageMetrics.from_measurements(
        MeasurementIngestionResult(
            total=1,
            transport_errors=1,
        ),
        expected=1,
        duration_seconds=1.0,
    )

    report = IngestionReport(
        execution_id="failed-execution",
        started_at=now,
        finished_at=now,
        duration_seconds=1.0,
        cows=cow_metrics,
        sensors=sensor_metrics,
        measurements=measurements,
    )

    assert report.total_failed == 1
    assert not report.is_successful
    assert report.status == "failed"
