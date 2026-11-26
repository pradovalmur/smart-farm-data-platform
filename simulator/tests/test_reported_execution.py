"""Tests for monitored ingestion execution."""

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, Mock
from uuid import UUID

import pytest

from smart_farm_simulator.datasets.reader import (
    DatasetReadError,
    ParquetDatasetReader,
)
from smart_farm_simulator.datasets.schemas import DatasetType
from smart_farm_simulator.ingestion.measurements import (
    MeasurementIngestionService,
)
from smart_farm_simulator.ingestion.registration import (
    RegistrationService,
)
from smart_farm_simulator.ingestion.results import (
    MeasurementIngestionResult,
    RegistrationResult,
)
from smart_farm_simulator.reporting.execution import (
    measure,
    run_reported_ingestion,
)


@pytest.fixture
def reader() -> Mock:
    reader = Mock(spec=ParquetDatasetReader)

    counts = {
        DatasetType.COWS: 128,
        DatasetType.SENSORS: 200,
        DatasetType.MEASUREMENTS: 1000,
    }

    reader.count_rows.side_effect = counts.__getitem__

    return reader


@pytest.fixture
def registration() -> Mock:
    service = Mock(spec=RegistrationService)

    service.register_cows = AsyncMock(
        return_value=RegistrationResult(
            dataset=DatasetType.COWS,
            total=128,
            existing=128,
            attempts=128,
        )
    )

    service.register_sensors = AsyncMock(
        return_value=RegistrationResult(
            dataset=DatasetType.SENSORS,
            total=200,
            existing=200,
            attempts=200,
        )
    )

    return service


@pytest.fixture
def measurements() -> Mock:
    service = Mock(spec=MeasurementIngestionService)

    service.ingest = AsyncMock(
        return_value=MeasurementIngestionResult(
            total=1000,
            existing=976,
            rejected=24,
            attempts=1000,
        )
    )

    return service


@pytest.mark.unit
async def test_measure_operation() -> None:
    operation = AsyncMock(return_value=123)

    result, duration = await measure(operation)

    assert result == 123
    assert duration >= 0.0

    operation.assert_awaited_once()


@pytest.mark.unit
async def test_reported_ingestion(
    reader: Mock,
    registration: Mock,
    measurements: Mock,
) -> None:
    report = await run_reported_ingestion(
        reader,
        registration,
        measurements,
    )

    assert UUID(report.execution_id).version == 4
    assert report.finished_at >= report.started_at
    assert report.duration_seconds >= 0.0
    assert report.total_processed == 1328
    assert report.total_accepted == 1304
    assert report.total_rejected == 24
    assert report.total_failed == 0
    assert report.is_successful

    assert report.measurements is not None
    assert report.measurements.expected == 1000

    registration.register_cows.assert_awaited_once()
    registration.register_sensors.assert_awaited_once()
    measurements.ingest.assert_awaited_once()

    assert reader.count_rows.call_count == 3
    assert measurements.ingest.call_args.kwargs["limit"] is None
    assert callable(measurements.ingest.call_args.kwargs["progress"])


@pytest.mark.unit
@pytest.mark.parametrize(
    ("limit", "expected"),
    [
        (0, 0),
        (100, 100),
        (1000, 1000),
        (2000, 1000),
    ],
)
async def test_reported_ingestion_limit(
    reader: Mock,
    registration: Mock,
    measurements: Mock,
    limit: int,
    expected: int,
) -> None:
    measurements.ingest.return_value = MeasurementIngestionResult(
        total=expected,
        created=expected,
        attempts=expected,
    )

    report = await run_reported_ingestion(
        reader,
        registration,
        measurements,
        limit=limit,
        progress_interval=100,
    )

    assert report.measurements is not None
    assert report.measurements.expected == expected
    assert report.measurements.processed == expected
    assert report.measurements.completion_rate == 100.0
    assert report.is_successful

    assert measurements.ingest.call_args.kwargs["limit"] == limit


@pytest.mark.unit
@pytest.mark.parametrize(
    "dataset",
    [DatasetType.COWS, DatasetType.SENSORS],
)
async def test_reference_failure_blocks_measurements(
    reader: Mock,
    registration: Mock,
    measurements: Mock,
    dataset: DatasetType,
) -> None:
    if dataset == DatasetType.COWS:
        registration.register_cows.return_value = RegistrationResult(
            dataset=DatasetType.COWS,
            total=128,
            existing=127,
            rejected=1,
        )
    else:
        registration.register_sensors.return_value = RegistrationResult(
            dataset=DatasetType.SENSORS,
            total=200,
            existing=199,
            conflicts=1,
        )

    report = await run_reported_ingestion(
        reader,
        registration,
        measurements,
    )

    assert report.measurements is None
    assert report.total_processed == 328
    assert not report.is_successful
    assert report.status == "failed"

    measurements.ingest.assert_not_awaited()


@pytest.mark.unit
async def test_incomplete_reference_blocks_measurements(
    reader: Mock,
    registration: Mock,
    measurements: Mock,
) -> None:
    registration.register_cows.return_value = RegistrationResult(
        dataset=DatasetType.COWS,
        total=127,
        existing=127,
    )

    report = await run_reported_ingestion(
        reader,
        registration,
        measurements,
    )

    assert report.cows.expected == 128
    assert report.cows.processed == 127
    assert not report.cows.is_successful
    assert report.measurements is None
    assert not report.is_successful

    measurements.ingest.assert_not_awaited()


@pytest.mark.unit
async def test_negative_measurement_limit(
    reader: Mock,
    registration: Mock,
    measurements: Mock,
) -> None:
    with pytest.raises(
        ValueError,
        match="Measurement limit cannot be negative",
    ):
        await run_reported_ingestion(
            reader,
            registration,
            measurements,
            limit=-1,
        )

    reader.count_rows.assert_not_called()


@pytest.mark.unit
async def test_invalid_progress_interval(
    reader: Mock,
    registration: Mock,
    measurements: Mock,
) -> None:
    with pytest.raises(
        ValueError,
        match="Progress interval must be positive",
    ):
        await run_reported_ingestion(
            reader,
            registration,
            measurements,
            progress_interval=0,
        )

    reader.count_rows.assert_not_called()


@pytest.mark.unit
async def test_dataset_read_failure(
    reader: Mock,
    registration: Mock,
    measurements: Mock,
) -> None:
    reader.count_rows.side_effect = DatasetReadError("Dataset unavailable")

    with pytest.raises(DatasetReadError):
        await run_reported_ingestion(
            reader,
            registration,
            measurements,
        )

    registration.register_cows.assert_not_awaited()
    measurements.ingest.assert_not_awaited()


@pytest.mark.unit
async def test_execution_cancellation(
    reader: Mock,
    registration: Mock,
    measurements: Mock,
) -> None:
    measurements.ingest.side_effect = asyncio.CancelledError()

    with pytest.raises(asyncio.CancelledError):
        await run_reported_ingestion(
            reader,
            registration,
            measurements,
        )


@pytest.mark.unit
async def test_real_reader_missing_metadata(
    tmp_path: Path,
    registration: Mock,
    measurements: Mock,
) -> None:
    reader = ParquetDatasetReader(
        data_dir=tmp_path,
        batch_size=10,
    )

    with pytest.raises(DatasetReadError):
        await run_reported_ingestion(
            reader,
            registration,
            measurements,
        )

    measurements.ingest.assert_not_awaited()
