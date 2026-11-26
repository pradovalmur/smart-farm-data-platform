"""Unit tests for ingestion report formatting and export."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from smart_farm_simulator.datasets.schemas import DatasetType
from smart_farm_simulator.ingestion.results import (
    MeasurementIngestionResult,
    RegistrationResult,
)
from smart_farm_simulator.reporting.metrics import (
    IngestionReport,
    StageMetrics,
)
from smart_farm_simulator.reporting.reporter import (
    export_json,
    format_report,
    format_stage,
)


@pytest.fixture
def report() -> IngestionReport:
    started = datetime(2026, 11, 26, tzinfo=UTC)

    return IngestionReport(
        execution_id="test-report",
        started_at=started,
        finished_at=started + timedelta(seconds=4),
        duration_seconds=4.0,
        cows=StageMetrics.from_registration(
            RegistrationResult(
                dataset=DatasetType.COWS,
                total=128,
                existing=128,
                attempts=128,
            ),
            expected=128,
            duration_seconds=1.0,
        ),
        sensors=StageMetrics.from_registration(
            RegistrationResult(
                dataset=DatasetType.SENSORS,
                total=200,
                existing=200,
                attempts=200,
            ),
            expected=200,
            duration_seconds=1.0,
        ),
        measurements=StageMetrics.from_measurements(
            MeasurementIngestionResult(
                total=1000,
                existing=976,
                rejected=24,
                attempts=1000,
            ),
            expected=1000,
            duration_seconds=2.0,
        ),
    )


@pytest.mark.unit
def test_format_stage(report: IngestionReport) -> None:
    assert report.measurements is not None

    text = format_stage(report.measurements)

    assert "Dataset: measurements" in text
    assert "Expected: 1,000" in text
    assert "Processed: 1,000" in text
    assert "Accepted: 976" in text
    assert "Rejected: 24" in text
    assert "Operational failures: 0" in text
    assert "Acceptance rate: 97.60%" in text
    assert "Completion rate: 100.00%" in text
    assert "Throughput: 500.00 records/s" in text
    assert "Successful: True" in text


@pytest.mark.unit
def test_format_consolidated_report(
    report: IngestionReport,
) -> None:
    text = format_report(report)

    assert "SMART FARM - INGESTION REPORT" in text
    assert "Execution ID: test-report" in text
    assert "Status: COMPLETED" in text
    assert "Dataset: cows" in text
    assert "Dataset: sensors" in text
    assert "Dataset: measurements" in text
    assert "EXECUTION SUMMARY" in text
    assert "Total processed: 1,328" in text
    assert "Total accepted: 1,304" in text
    assert "Total rejected: 24" in text
    assert "Duration: 4.000s" in text
    assert "Throughput: 332.00 records/s" in text


@pytest.mark.unit
def test_format_skipped_measurements(
    report: IngestionReport,
) -> None:
    skipped = IngestionReport(
        execution_id=report.execution_id,
        started_at=report.started_at,
        finished_at=report.finished_at,
        duration_seconds=report.duration_seconds,
        cows=report.cows,
        sensors=report.sensors,
        measurements=None,
    )

    text = format_report(skipped)

    assert "Measurement ingestion skipped" in text
    assert "Status: FAILED" in text


@pytest.mark.unit
def test_export_json(
    report: IngestionReport,
    tmp_path: Path,
) -> None:
    destination = tmp_path / "reports" / "ingestion.json"

    result = export_json(report, destination)

    assert result == destination
    assert destination.is_file()

    content = destination.read_text(encoding="utf-8")
    data = json.loads(content)

    assert data == report.to_dict()
    assert content.endswith("\n")


@pytest.mark.unit
def test_export_existing_directory(
    report: IngestionReport,
    tmp_path: Path,
) -> None:
    destination = tmp_path / "ingestion.json"

    export_json(report, destination)
    export_json(report, destination)

    assert json.loads(destination.read_text(encoding="utf-8")) == report.to_dict()
