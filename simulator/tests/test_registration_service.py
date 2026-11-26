"""Unit tests for reference entity registration."""

import asyncio
import json
from datetime import date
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
    ParquetDatasetReader,
)
from smart_farm_simulator.datasets.schemas import DatasetType
from smart_farm_simulator.http.client import SmartFarmClient
from smart_farm_simulator.http.retry import RetryExecutor, RetryPolicy
from smart_farm_simulator.ingestion.registration import RegistrationService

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
        batch_size=1,
    )


@pytest.fixture
def reader(tmp_path: Path) -> ParquetDatasetReader:
    cows = pa.table(
        {
            "id": [COW_ID],
            "name": ["Bella"],
            "birthdate": [date(2020, 1, 9)],
        }
    )

    sensors = pa.table(
        {
            "id": [SENSOR_ID],
            "unit": ["kg"],
        }
    )

    pq.write_table(cows, tmp_path / "cows.parquet")
    pq.write_table(sensors, tmp_path / "sensors.parquet")

    return ParquetDatasetReader(
        data_dir=tmp_path,
        batch_size=1,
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
async def test_register_all(
    settings: SimulatorSettings,
    reader: ParquetDatasetReader,
    executor: RetryExecutor,
    sleep: AsyncMock,
) -> None:
    paths: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        paths.append(request.url.path)

        assert request.method == "POST"

        if request.url.path == f"/cows/{COW_ID}":
            assert json.loads(request.content) == {
                "name": "Bella",
                "birthdate": "2020-01-09",
            }
        else:
            assert request.url.path == f"/sensors/{SENSOR_ID}"
            assert json.loads(request.content) == {"unit": "kg"}

        return httpx.Response(201)

    async with SmartFarmClient(
        settings,
        transport=httpx.MockTransport(handler),
    ) as client:
        service = RegistrationService(reader, client, executor)
        result = await service.register_all()

    assert paths == [
        f"/cows/{COW_ID}",
        f"/sensors/{SENSOR_ID}",
    ]

    assert result.total == 2
    assert result.successful == 2
    assert result.failed == 0
    assert result.retries == 0
    assert result.is_successful

    assert result.cows.dataset == DatasetType.COWS
    assert result.sensors.dataset == DatasetType.SENSORS

    assert result.cows.created == 1
    assert result.sensors.created == 1

    sleep.assert_not_awaited()


@pytest.mark.unit
async def test_idempotent_registration(
    settings: SimulatorSettings,
    reader: ParquetDatasetReader,
    executor: RetryExecutor,
) -> None:
    registered: set[str] = set()

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path

        if path in registered:
            return httpx.Response(200)

        registered.add(path)
        return httpx.Response(201)

    async with SmartFarmClient(
        settings,
        transport=httpx.MockTransport(handler),
    ) as client:
        service = RegistrationService(reader, client, executor)

        first = await service.register_all()
        second = await service.register_all()

    assert first.cows.created == 1
    assert first.sensors.created == 1

    assert second.cows.created == 0
    assert second.sensors.created == 0

    assert second.cows.existing == 1
    assert second.sensors.existing == 1
    assert second.is_successful

    assert len(registered) == 2


@pytest.mark.unit
@pytest.mark.parametrize(
    ("status_code", "counter", "expected_attempts"),
    [
        (201, "created", 1),
        (200, "existing", 1),
        (400, "rejected", 1),
        (422, "rejected", 1),
        (409, "conflicts", 1),
        (401, "http_errors", 1),
        (403, "http_errors", 1),
        (404, "http_errors", 1),
        (204, "http_errors", 1),
        (429, "http_errors", 4),
        (500, "http_errors", 4),
        (503, "http_errors", 4),
    ],
)
async def test_registration_response_classification(
    settings: SimulatorSettings,
    reader: ParquetDatasetReader,
    executor: RetryExecutor,
    sleep: AsyncMock,
    status_code: int,
    counter: str,
    expected_attempts: int,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code)

    async with SmartFarmClient(
        settings,
        transport=httpx.MockTransport(handler),
    ) as client:
        service = RegistrationService(reader, client, executor)
        result = await service.register_cows()

    assert result.total == 1
    assert getattr(result, counter) == 1
    assert result.attempts == expected_attempts
    assert result.retries == expected_attempts - 1
    assert sleep.await_count == expected_attempts - 1

    assert result.successful + result.failed == result.total
    assert result.is_successful == (status_code in {200, 201})


@pytest.mark.unit
async def test_registration_recovers_after_retry(
    settings: SimulatorSettings,
    reader: ParquetDatasetReader,
    executor: RetryExecutor,
    sleep: AsyncMock,
) -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1

        if calls < 3:
            return httpx.Response(503)

        return httpx.Response(201)

    async with SmartFarmClient(
        settings,
        transport=httpx.MockTransport(handler),
    ) as client:
        service = RegistrationService(reader, client, executor)
        result = await service.register_cows()

    assert result.created == 1
    assert result.attempts == 3
    assert result.retries == 2
    assert result.failed == 0
    assert result.is_successful

    assert calls == 3
    assert sleep.await_count == 2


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
        service = RegistrationService(reader, client, executor)
        result = await service.register_cows()

    assert result.total == 1
    assert result.transport_errors == 1
    assert result.attempts == 4
    assert result.retries == 3
    assert result.failed == 1
    assert not result.is_successful

    assert sleep.await_count == 3


@pytest.mark.unit
async def test_serialization_error(
    settings: SimulatorSettings,
    reader: ParquetDatasetReader,
    executor: RetryExecutor,
    tmp_path: Path,
) -> None:
    pq.write_table(
        pa.table(
            {
                "id": ["invalid-uuid", COW_ID],
                "name": ["Invalid", "Bella"],
                "birthdate": [
                    date(2020, 1, 9),
                    date(2020, 1, 9),
                ],
            }
        ),
        tmp_path / "cows.parquet",
    )

    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1

        assert request.url.path == f"/cows/{COW_ID}"

        return httpx.Response(201)

    async with SmartFarmClient(
        settings,
        transport=httpx.MockTransport(handler),
    ) as client:
        service = RegistrationService(reader, client, executor)
        result = await service.register_cows()

    assert result.total == 2
    assert result.serialization_errors == 1
    assert result.created == 1
    assert result.attempts == 1
    assert result.failed == 1
    assert not result.is_successful
    assert calls == 1


@pytest.mark.unit
async def test_continue_after_transport_failure(
    settings: SimulatorSettings,
    reader: ParquetDatasetReader,
    executor: RetryExecutor,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.startswith("/cows/"):
            raise httpx.ConnectError(
                "Connection unavailable",
                request=request,
            )

        return httpx.Response(201)

    async with SmartFarmClient(
        settings,
        transport=httpx.MockTransport(handler),
    ) as client:
        service = RegistrationService(reader, client, executor)
        result = await service.register_all()

    assert result.cows.transport_errors == 1
    assert result.sensors.created == 1
    assert result.total == 2
    assert result.successful == 1
    assert result.failed == 1
    assert result.retries == 3
    assert not result.is_successful


@pytest.mark.unit
async def test_non_retryable_transport_error_propagates(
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
        service = RegistrationService(reader, client, executor)

        with pytest.raises(httpx.UnsupportedProtocol):
            await service.register_cows()


@pytest.mark.unit
async def test_dataset_read_error_propagates(
    settings: SimulatorSettings,
    reader: ParquetDatasetReader,
    executor: RetryExecutor,
    tmp_path: Path,
) -> None:
    (tmp_path / "cows.parquet").unlink()

    def handler(request: httpx.Request) -> httpx.Response:
        pytest.fail("HTTP request should not be executed")

    async with SmartFarmClient(
        settings,
        transport=httpx.MockTransport(handler),
    ) as client:
        service = RegistrationService(reader, client, executor)

        with pytest.raises(DatasetReadError):
            await service.register_cows()


@pytest.mark.unit
async def test_registration_cancellation(
    settings: SimulatorSettings,
    reader: ParquetDatasetReader,
    executor: RetryExecutor,
) -> None:
    calls = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1

        raise asyncio.CancelledError

    async with SmartFarmClient(
        settings,
        transport=httpx.MockTransport(handler),
    ) as client:
        service = RegistrationService(reader, client, executor)

        with pytest.raises(asyncio.CancelledError):
            await service.register_all()

    assert calls == 1


@pytest.mark.unit
async def test_empty_dataset(
    settings: SimulatorSettings,
    reader: ParquetDatasetReader,
    executor: RetryExecutor,
    tmp_path: Path,
) -> None:
    pq.write_table(
        pa.table(
            {
                "id": pa.array([], type=pa.string()),
                "name": pa.array([], type=pa.string()),
                "birthdate": pa.array([], type=pa.date32()),
            }
        ),
        tmp_path / "cows.parquet",
    )

    def handler(request: httpx.Request) -> httpx.Response:
        pytest.fail("Empty datasets must not generate HTTP requests")

    async with SmartFarmClient(
        settings,
        transport=httpx.MockTransport(handler),
    ) as client:
        service = RegistrationService(reader, client, executor)
        result = await service.register_cows()

    assert result.total == 0
    assert result.successful == 0
    assert result.failed == 0
    assert result.attempts == 0
    assert result.is_successful
