"""Tests for bounded concurrent measurement ingestion."""

import asyncio
import json
from pathlib import Path
from unittest.mock import AsyncMock

import httpx
import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from pydantic import HttpUrl

from smart_farm_simulator.config import SimulatorSettings
from smart_farm_simulator.datasets.reader import (
    DatasetReadError,
    DatasetRecord,
    ParquetDatasetReader,
)
from smart_farm_simulator.http.client import SmartFarmClient
from smart_farm_simulator.http.retry import RetryExecutor, RetryPolicy
from smart_farm_simulator.ingestion.measurements import (
    MeasurementIngestionService,
)

COW_ID = "3321b86f-3afb-4971-a773-3ae7c62bafec"
SENSOR_ID = "77a60975-bbd5-481f-b509-98480b70c9fd"


@pytest.fixture
def settings(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> SimulatorSettings:
    monkeypatch.chdir(tmp_path)

    for variable in (
        "API_BASE_URL",
        "DATA_DIR",
        "BATCH_SIZE",
        "INGESTION_CONCURRENCY",
        "HTTP_TIMEOUT",
        "HTTP_CONNECT_TIMEOUT",
        "RETRY_MAX_ATTEMPTS",
        "RETRY_BASE_DELAY",
        "RETRY_MAX_DELAY",
    ):
        monkeypatch.delenv(variable, raising=False)

    return SimulatorSettings(
        api_base_url=HttpUrl("http://smart-farm.test:8000"),
        data_dir=tmp_path,
        batch_size=3,
        ingestion_concurrency=4,
    )


def write_measurements(
    path: Path,
    values: list[float | None],
) -> None:
    size = len(values)

    table = pa.table(
        {
            "cow_id": pa.array(
                [COW_ID] * size,
                type=pa.string(),
            ),
            "sensor_id": pa.array(
                [SENSOR_ID] * size,
                type=pa.string(),
            ),
            "timestamp": pa.array(
                [1720605600.0 + index for index in range(size)],
                type=pa.float64(),
            ),
            "value": pa.array(
                values,
                type=pa.float64(),
            ),
        }
    )

    pq.write_table(table, path / "measurements.parquet")


@pytest.fixture
def reader(tmp_path: Path) -> ParquetDatasetReader:
    write_measurements(
        tmp_path,
        [450.5] * 10,
    )

    return ParquetDatasetReader(
        data_dir=tmp_path,
        batch_size=3,
    )


@pytest.fixture
def sleep() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def executor(sleep: AsyncMock) -> RetryExecutor:
    return RetryExecutor(
        RetryPolicy(
            max_attempts=4,
            base_delay=1.0,
            max_delay=30.0,
        ),
        sleep=sleep,
    )


@pytest.mark.unit
@pytest.mark.parametrize("concurrency", [0, -1])
async def test_invalid_concurrency(
    settings: SimulatorSettings,
    reader: ParquetDatasetReader,
    executor: RetryExecutor,
    concurrency: int,
) -> None:
    async with SmartFarmClient(settings) as client:
        with pytest.raises(
            ValueError,
            match="Concurrency must be greater than zero",
        ):
            MeasurementIngestionService(
                reader,
                client,
                executor,
                concurrency=concurrency,
            )


@pytest.mark.unit
async def test_negative_limit(
    settings: SimulatorSettings,
    reader: ParquetDatasetReader,
    executor: RetryExecutor,
) -> None:
    async with SmartFarmClient(settings) as client:
        service = MeasurementIngestionService(
            reader,
            client,
            executor,
        )

        with pytest.raises(
            ValueError,
            match="Measurement limit cannot be negative",
        ):
            await service.ingest(limit=-1)


@pytest.mark.unit
@pytest.mark.parametrize(
    ("limit", "expected"),
    [
        (None, 10),
        (0, 0),
        (1, 1),
        (5, 5),
        (10, 10),
        (20, 10),
    ],
)
async def test_measurement_limit(
    settings: SimulatorSettings,
    reader: ParquetDatasetReader,
    executor: RetryExecutor,
    limit: int | None,
    expected: int,
) -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1

        assert request.method == "POST"
        assert request.url.path == "/measurements"

        return httpx.Response(201)

    async with SmartFarmClient(
        settings,
        transport=httpx.MockTransport(handler),
    ) as client:
        service = MeasurementIngestionService(
            reader,
            client,
            executor,
            concurrency=4,
        )

        result = await service.ingest(limit=limit)

    assert calls == expected
    assert result.total == expected
    assert result.created == expected
    assert result.accepted == expected
    assert result.attempts == expected
    assert result.accounted_for == expected
    assert result.is_successful


@pytest.mark.unit
@pytest.mark.parametrize(
    ("status_code", "counter", "attempts"),
    [
        (201, "created", 1),
        (200, "existing", 1),
        (400, "rejected", 1),
        (422, "rejected", 1),
        (409, "conflicts", 1),
        (404, "not_found", 1),
        (401, "http_errors", 1),
        (403, "http_errors", 1),
        (204, "http_errors", 1),
        (429, "http_errors", 4),
        (500, "http_errors", 4),
        (503, "http_errors", 4),
    ],
)
async def test_response_classification(
    settings: SimulatorSettings,
    reader: ParquetDatasetReader,
    executor: RetryExecutor,
    sleep: AsyncMock,
    status_code: int,
    counter: str,
    attempts: int,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code)

    async with SmartFarmClient(
        settings,
        transport=httpx.MockTransport(handler),
    ) as client:
        service = MeasurementIngestionService(
            reader,
            client,
            executor,
            concurrency=2,
        )

        result = await service.ingest(limit=1)

    assert result.total == 1
    assert getattr(result, counter) == 1
    assert result.attempts == attempts
    assert result.retries == attempts - 1
    assert result.accounted_for == 1
    assert sleep.await_count == attempts - 1

    assert result.is_successful == (status_code in {200, 201, 400, 422})


@pytest.mark.unit
async def test_preserve_invalid_measurements(
    settings: SimulatorSettings,
    reader: ParquetDatasetReader,
    executor: RetryExecutor,
    tmp_path: Path,
) -> None:
    write_measurements(
        tmp_path,
        [450.5, None, -10.0, 0.0],
    )

    received: list[float | None] = []

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        value = payload["value"]

        received.append(value)

        if value is None or value <= 0:
            return httpx.Response(422)

        return httpx.Response(201)

    async with SmartFarmClient(
        settings,
        transport=httpx.MockTransport(handler),
    ) as client:
        service = MeasurementIngestionService(
            reader,
            client,
            executor,
            concurrency=2,
        )

        result = await service.ingest()

    assert len(received) == 4
    assert None in received
    assert -10.0 in received
    assert 0.0 in received
    assert 450.5 in received

    assert result.created == 1
    assert result.rejected == 3
    assert result.failed == 0
    assert result.is_successful


@pytest.mark.unit
async def test_serialization_failure(
    settings: SimulatorSettings,
    reader: ParquetDatasetReader,
    executor: RetryExecutor,
    tmp_path: Path,
) -> None:
    write_measurements(
        tmp_path,
        [450.5, float("inf"), 451.0],
    )

    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1

        return httpx.Response(201)

    async with SmartFarmClient(
        settings,
        transport=httpx.MockTransport(handler),
    ) as client:
        service = MeasurementIngestionService(
            reader,
            client,
            executor,
            concurrency=2,
        )

        result = await service.ingest()

    assert result.total == 3
    assert result.created == 2
    assert result.serialization_errors == 1
    assert result.attempts == 2
    assert result.failed == 1
    assert result.accounted_for == 3
    assert not result.is_successful
    assert calls == 2


@pytest.mark.unit
async def test_transport_retry_exhaustion(
    settings: SimulatorSettings,
    reader: ParquetDatasetReader,
    executor: RetryExecutor,
    sleep: AsyncMock,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError(
            "Connection unavailable",
            request=request,
        )

    async with SmartFarmClient(
        settings,
        transport=httpx.MockTransport(handler),
    ) as client:
        service = MeasurementIngestionService(
            reader,
            client,
            executor,
            concurrency=2,
        )

        result = await service.ingest(limit=2)

    assert result.total == 2
    assert result.transport_errors == 2
    assert result.attempts == 8
    assert result.retries == 6
    assert result.failed == 2
    assert result.accounted_for == 2
    assert not result.is_successful

    assert sleep.await_count == 6


@pytest.mark.unit
async def test_recovery_after_retry(
    settings: SimulatorSettings,
    reader: ParquetDatasetReader,
    executor: RetryExecutor,
    sleep: AsyncMock,
) -> None:
    requests: list[bytes] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request.content)

        if len(requests) == 1:
            return httpx.Response(503)

        return httpx.Response(201)

    async with SmartFarmClient(
        settings,
        transport=httpx.MockTransport(handler),
    ) as client:
        service = MeasurementIngestionService(
            reader,
            client,
            executor,
            concurrency=2,
        )

        result = await service.ingest(limit=1)

    assert result.created == 1
    assert result.attempts == 2
    assert result.retries == 1
    assert result.failed == 0
    assert result.is_successful

    assert len(requests) == 2
    assert requests[0] == requests[1]

    sleep.assert_awaited_once()


@pytest.mark.unit
async def test_idempotent_ingestion(
    settings: SimulatorSettings,
    reader: ParquetDatasetReader,
    executor: RetryExecutor,
) -> None:
    registered: set[tuple[str, str, str]] = set()

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)

        key = (
            payload["cow_id"],
            payload["sensor_id"],
            payload["measured_at"],
        )

        if key in registered:
            return httpx.Response(200)

        registered.add(key)

        return httpx.Response(201)

    async with SmartFarmClient(
        settings,
        transport=httpx.MockTransport(handler),
    ) as client:
        service = MeasurementIngestionService(
            reader,
            client,
            executor,
            concurrency=4,
        )

        first = await service.ingest()
        second = await service.ingest()

    assert first.created == 10
    assert first.existing == 0
    assert first.is_successful

    assert second.created == 0
    assert second.existing == 10
    assert second.is_successful

    assert len(registered) == 10


@pytest.mark.unit
async def test_empty_dataset(
    settings: SimulatorSettings,
    reader: ParquetDatasetReader,
    executor: RetryExecutor,
    tmp_path: Path,
) -> None:
    write_measurements(tmp_path, [])

    def handler(request: httpx.Request) -> httpx.Response:
        pytest.fail("Empty dataset must not generate requests")

    async with SmartFarmClient(
        settings,
        transport=httpx.MockTransport(handler),
    ) as client:
        service = MeasurementIngestionService(
            reader,
            client,
            executor,
            concurrency=4,
        )

        result = await service.ingest()

    assert result.total == 0
    assert result.attempts == 0
    assert result.accounted_for == 0
    assert result.is_successful


@pytest.mark.unit
async def test_dataset_read_failure(
    settings: SimulatorSettings,
    reader: ParquetDatasetReader,
    executor: RetryExecutor,
    tmp_path: Path,
) -> None:
    (tmp_path / "measurements.parquet").unlink()

    def handler(request: httpx.Request) -> httpx.Response:
        pytest.fail("Missing dataset must not generate requests")

    async with SmartFarmClient(
        settings,
        transport=httpx.MockTransport(handler),
    ) as client:
        service = MeasurementIngestionService(
            reader,
            client,
            executor,
            concurrency=4,
        )

        with pytest.RaisesGroup(DatasetReadError):
            await asyncio.wait_for(
                service.ingest(),
                timeout=5.0,
            )


@pytest.mark.unit
async def test_fatal_transport_failure(
    settings: SimulatorSettings,
    reader: ParquetDatasetReader,
    executor: RetryExecutor,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.UnsupportedProtocol(
            "Unsupported protocol",
            request=request,
        )

    async with SmartFarmClient(
        settings,
        transport=httpx.MockTransport(handler),
    ) as client:
        service = MeasurementIngestionService(
            reader,
            client,
            executor,
            concurrency=1,
        )

        with pytest.RaisesGroup(httpx.UnsupportedProtocol):
            await asyncio.wait_for(
                service.ingest(),
                timeout=5.0,
            )


@pytest.mark.unit
@pytest.mark.parametrize("concurrency", [1, 2, 4])
async def test_bounded_concurrency(
    settings: SimulatorSettings,
    reader: ParquetDatasetReader,
    executor: RetryExecutor,
    concurrency: int,
) -> None:
    active = 0
    maximum_active = 0
    calls = 0

    saturated = asyncio.Event()
    release = asyncio.Event()

    async def handler(
        request: httpx.Request,
    ) -> httpx.Response:
        nonlocal active, maximum_active, calls

        calls += 1
        active += 1
        maximum_active = max(maximum_active, active)

        if active == concurrency:
            saturated.set()

        try:
            await release.wait()

            return httpx.Response(201)

        finally:
            active -= 1

    async with SmartFarmClient(
        settings,
        transport=httpx.MockTransport(handler),
    ) as client:
        service = MeasurementIngestionService(
            reader,
            client,
            executor,
            concurrency=concurrency,
        )

        task = asyncio.create_task(service.ingest())

        try:
            await asyncio.wait_for(
                saturated.wait(),
                timeout=5.0,
            )

            assert active == concurrency
            assert calls == concurrency

            release.set()

            result = await asyncio.wait_for(
                task,
                timeout=5.0,
            )

        finally:
            if not task.done():
                task.cancel()
                await asyncio.gather(
                    task,
                    return_exceptions=True,
                )

    assert maximum_active == concurrency
    assert active == 0
    assert calls == 10
    assert result.created == 10
    assert result.is_successful


@pytest.mark.unit
async def test_producer_backpressure(
    settings: SimulatorSettings,
    reader: ParquetDatasetReader,
    executor: RetryExecutor,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from collections.abc import Generator

    produced = 0
    closed = asyncio.Event()
    active = 0

    queue_saturated = asyncio.Event()
    release = asyncio.Event()

    def records() -> Generator[DatasetRecord, None, None]:
        nonlocal produced

        try:
            for index in range(100):
                produced += 1

                if produced == 7:
                    queue_saturated.set()

                yield {
                    "cow_id": COW_ID,
                    "sensor_id": SENSOR_ID,
                    "timestamp": 1720605600.0 + index,
                    "value": 450.5,
                }

        finally:
            closed.set()

    monkeypatch.setattr(
        reader,
        "iter_records",
        lambda dataset: records(),
    )

    async def handler(
        request: httpx.Request,
    ) -> httpx.Response:
        nonlocal active

        active += 1

        try:
            await release.wait()
            return httpx.Response(201)

        finally:
            active -= 1

    async with SmartFarmClient(
        settings,
        transport=httpx.MockTransport(handler),
    ) as client:
        service = MeasurementIngestionService(
            reader,
            client,
            executor,
            concurrency=2,
        )

        task = asyncio.create_task(service.ingest())

        try:
            await asyncio.wait_for(
                queue_saturated.wait(),
                timeout=5.0,
            )

            assert active == 2
            assert produced == 7
            assert not closed.is_set()

            release.set()

            result = await asyncio.wait_for(
                task,
                timeout=5.0,
            )

        finally:
            if not task.done():
                task.cancel()
                await asyncio.gather(
                    task,
                    return_exceptions=True,
                )

    assert produced == 100
    assert closed.is_set()
    assert result.created == 100
    assert result.is_successful


@pytest.mark.unit
async def test_ingestion_cancellation(
    settings: SimulatorSettings,
    reader: ParquetDatasetReader,
    executor: RetryExecutor,
) -> None:
    active = 0
    started = asyncio.Event()
    release = asyncio.Event()

    async def handler(
        request: httpx.Request,
    ) -> httpx.Response:
        nonlocal active

        active += 1

        if active == 2:
            started.set()

        try:
            await release.wait()
            return httpx.Response(201)

        finally:
            active -= 1

    async with SmartFarmClient(
        settings,
        transport=httpx.MockTransport(handler),
    ) as client:
        service = MeasurementIngestionService(
            reader,
            client,
            executor,
            concurrency=2,
        )

        task = asyncio.create_task(service.ingest())

        try:
            await asyncio.wait_for(
                started.wait(),
                timeout=5.0,
            )

            task.cancel()

            with pytest.raises(asyncio.CancelledError):
                await asyncio.wait_for(
                    task,
                    timeout=5.0,
                )

        finally:
            if not task.done():
                task.cancel()
                await asyncio.gather(
                    task,
                    return_exceptions=True,
                )

    assert active == 0
    assert task.cancelled()
    assert client.is_closed


@pytest.mark.unit
async def test_ingestion_progress_callback(
    settings: SimulatorSettings,
    reader: ParquetDatasetReader,
    executor: RetryExecutor,
    tmp_path: Path,
) -> None:
    write_measurements(
        tmp_path,
        [450.5, None, -10.0, 0.0, float("inf")],
    )

    progress: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        value = payload["value"]

        if value is None or value <= 0:
            return httpx.Response(422)

        return httpx.Response(201)

    async with SmartFarmClient(
        settings,
        transport=httpx.MockTransport(handler),
    ) as client:
        service = MeasurementIngestionService(
            reader,
            client,
            executor,
            concurrency=2,
        )

        result = await service.ingest(
            progress=progress.append,
        )

    assert progress == [1, 2, 3, 4, 5]
    assert result.total == 5
    assert result.accepted == 1
    assert result.rejected == 3
    assert result.serialization_errors == 1
    assert result.accounted_for == 5
    assert not result.is_successful
