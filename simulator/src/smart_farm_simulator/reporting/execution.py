"""Execute ingestion with consolidated metrics."""

from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from functools import partial
from time import perf_counter
from uuid import uuid4

from smart_farm_simulator.datasets.reader import (
    ParquetDatasetReader,
)
from smart_farm_simulator.datasets.schemas import DatasetType
from smart_farm_simulator.ingestion.measurements import (
    MeasurementIngestionService,
)
from smart_farm_simulator.ingestion.registration import (
    RegistrationService,
)
from smart_farm_simulator.reporting.metrics import (
    IngestionReport,
    StageMetrics,
)
from smart_farm_simulator.reporting.progress import (
    ProgressReporter,
)


async def measure[T](
    operation: Callable[[], Awaitable[T]],
) -> tuple[T, float]:
    """Execute an asynchronous operation and measure its duration."""
    started = perf_counter()
    result = await operation()

    return result, perf_counter() - started


async def run_reported_ingestion(
    reader: ParquetDatasetReader,
    registration: RegistrationService,
    measurements: MeasurementIngestionService,
    *,
    limit: int | None = None,
    progress_interval: int = 10000,
) -> IngestionReport:
    """Execute reference and measurement ingestion with metrics."""
    if limit is not None and limit < 0:
        raise ValueError("Measurement limit cannot be negative")

    if progress_interval < 1:
        raise ValueError("Progress interval must be positive")

    execution_id = str(uuid4())
    started_at = datetime.now(UTC)
    started = perf_counter()

    expected_cows = reader.count_rows(DatasetType.COWS)
    expected_sensors = reader.count_rows(DatasetType.SENSORS)
    expected_measurements = reader.count_rows(DatasetType.MEASUREMENTS)

    if limit is not None:
        expected_measurements = min(
            expected_measurements,
            limit,
        )

    cow_result, cow_duration = await measure(registration.register_cows)

    cows = StageMetrics.from_registration(
        cow_result,
        expected_cows,
        cow_duration,
    )

    sensor_result, sensor_duration = await measure(registration.register_sensors)

    sensors = StageMetrics.from_registration(
        sensor_result,
        expected_sensors,
        sensor_duration,
    )

    measurement_metrics: StageMetrics | None = None

    if cows.is_successful and sensors.is_successful:
        progress = ProgressReporter(
            expected=expected_measurements,
            interval=progress_interval,
        )

        measurement_result, measurement_duration = await measure(
            partial(
                measurements.ingest,
                limit=limit,
                progress=progress,
            )
        )

        measurement_metrics = StageMetrics.from_measurements(
            measurement_result,
            expected_measurements,
            measurement_duration,
        )

    return IngestionReport(
        execution_id=execution_id,
        started_at=started_at,
        finished_at=datetime.now(UTC),
        duration_seconds=perf_counter() - started,
        cows=cows,
        sensors=sensors,
        measurements=measurement_metrics,
    )
