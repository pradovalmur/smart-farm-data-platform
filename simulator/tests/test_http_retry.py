"""Unit tests for asynchronous retry execution."""

import asyncio
from datetime import UTC, datetime, timedelta
from email.utils import format_datetime
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
import pytest

from smart_farm_simulator.config import SimulatorSettings
from smart_farm_simulator.http.errors import ResponseCategory
from smart_farm_simulator.http.retry import (
    RetryExecutor,
    RetryExhaustedError,
    RetryPolicy,
    parse_retry_after,
)


@pytest.fixture(autouse=True)
def isolate_settings(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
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


@pytest.fixture
def policy() -> RetryPolicy:
    return RetryPolicy(
        max_attempts=4,
        base_delay=1.0,
        max_delay=30.0,
    )


@pytest.mark.unit
def test_policy_from_settings() -> None:
    settings = SimulatorSettings(
        retry_max_attempts=5,
        retry_base_delay=2.0,
        retry_max_delay=20.0,
    )

    policy = RetryPolicy.from_settings(settings)

    assert policy.max_attempts == 5
    assert policy.base_delay == 2.0
    assert policy.max_delay == 20.0


@pytest.mark.unit
@pytest.mark.parametrize(
    ("attempt", "maximum"),
    [(1, 1.0), (2, 2.0), (3, 4.0), (10, 30.0)],
)
def test_exponential_backoff(
    policy: RetryPolicy,
    attempt: int,
    maximum: float,
) -> None:
    executor = RetryExecutor(policy)

    for _ in range(100):
        delay = executor.calculate_delay(attempt)

        assert 0.0 <= delay <= maximum


@pytest.mark.unit
def test_backoff_upper_bound(
    policy: RetryPolicy,
) -> None:
    executor = RetryExecutor(policy)

    with patch(
        "smart_farm_simulator.http.retry.SystemRandom.uniform",
        return_value=30.0,
    ) as uniform:
        assert executor.calculate_delay(10) == 30.0

    uniform.assert_called_once_with(0.0, 30.0)


@pytest.mark.unit
@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, None),
        ("0", 0.0),
        ("5", 5.0),
        (" 10 ", 10.0),
        ("invalid", None),
        ("", None),
        ("-1", None),
        ("1.5", None),
        ("9" * 400, None),
        ("Wed, 01 Jan 2025 12:00:00", None),
    ],
)
def test_parse_retry_after(
    value: str | None,
    expected: float | None,
) -> None:
    assert parse_retry_after(value) == expected


@pytest.mark.unit
def test_retry_after_future_date() -> None:
    now = datetime.now(UTC)
    future = now + timedelta(seconds=20)

    value = format_datetime(future, usegmt=True)
    delay = parse_retry_after(value)

    assert delay is not None
    assert 18.0 <= delay <= 20.0


@pytest.mark.unit
def test_retry_after_past_date() -> None:
    past = datetime.now(UTC) - timedelta(days=1)

    value = format_datetime(past, usegmt=True)

    assert parse_retry_after(value) == 0.0


@pytest.mark.unit
def test_retry_after_parser_returns_none() -> None:
    with patch(
        "smart_farm_simulator.http.retry.parsedate_to_datetime",
        return_value=None,
    ):
        assert parse_retry_after("invalid") is None


@pytest.mark.unit
async def test_immediate_success(
    policy: RetryPolicy,
) -> None:
    sleep = AsyncMock()
    operation = AsyncMock(
        return_value=httpx.Response(201),
    )

    executor = RetryExecutor(policy, sleep=sleep)
    result = await executor.execute(operation)

    assert result.response.status_code == 201
    assert result.category == ResponseCategory.SUCCESS
    assert result.attempts == 1
    assert result.retries == 0

    operation.assert_awaited_once()
    sleep.assert_not_awaited()


@pytest.mark.unit
@pytest.mark.parametrize(
    "status_code",
    [408, 429, 500, 502, 503, 504],
)
async def test_retryable_response_recovers(
    policy: RetryPolicy,
    status_code: int,
) -> None:
    sleep = AsyncMock()
    operation = AsyncMock(
        side_effect=[
            httpx.Response(status_code),
            httpx.Response(201),
        ],
    )

    executor = RetryExecutor(policy, sleep=sleep)
    result = await executor.execute(operation)

    assert result.category == ResponseCategory.SUCCESS
    assert result.attempts == 2
    assert result.retries == 1
    assert operation.await_count == 2

    sleep.assert_awaited_once()


@pytest.mark.unit
@pytest.mark.parametrize(
    "status_code",
    [400, 401, 403, 404, 409, 422, 501, 307],
)
async def test_permanent_response_not_retried(
    policy: RetryPolicy,
    status_code: int,
) -> None:
    sleep = AsyncMock()
    operation = AsyncMock(
        return_value=httpx.Response(status_code),
    )

    executor = RetryExecutor(policy, sleep=sleep)
    result = await executor.execute(operation)

    assert result.response.status_code == status_code
    assert result.attempts == 1
    assert result.retries == 0

    operation.assert_awaited_once()
    sleep.assert_not_awaited()


@pytest.mark.unit
async def test_http_retry_exhaustion(
    policy: RetryPolicy,
) -> None:
    sleep = AsyncMock()
    operation = AsyncMock(
        return_value=httpx.Response(503),
    )

    executor = RetryExecutor(policy, sleep=sleep)
    result = await executor.execute(operation)

    assert result.response.status_code == 503
    assert result.category == ResponseCategory.RETRYABLE_ERROR
    assert result.attempts == 4
    assert result.retries == 3
    assert operation.await_count == 4
    assert sleep.await_count == 3


@pytest.mark.unit
async def test_transport_failure_recovers(
    policy: RetryPolicy,
) -> None:
    sleep = AsyncMock()
    operation = AsyncMock(
        side_effect=[
            httpx.ConnectError("Temporary failure"),
            httpx.Response(201),
        ],
    )

    executor = RetryExecutor(policy, sleep=sleep)
    result = await executor.execute(operation)

    assert result.category == ResponseCategory.SUCCESS
    assert result.attempts == 2
    assert result.retries == 1

    sleep.assert_awaited_once()


@pytest.mark.unit
async def test_transport_retry_exhaustion(
    policy: RetryPolicy,
) -> None:
    sleep = AsyncMock()
    error = httpx.ConnectError("Connection unavailable")
    operation = AsyncMock(side_effect=error)

    executor = RetryExecutor(policy, sleep=sleep)

    with pytest.raises(RetryExhaustedError) as captured:
        await executor.execute(operation)

    assert captured.value.attempts == 4
    assert captured.value.error is error
    assert captured.value.__cause__ is error
    assert operation.await_count == 4
    assert sleep.await_count == 3


@pytest.mark.unit
async def test_non_retryable_transport_error(
    policy: RetryPolicy,
) -> None:
    sleep = AsyncMock()
    operation = AsyncMock(
        side_effect=httpx.UnsupportedProtocol(
            "Unsupported protocol",
        ),
    )

    executor = RetryExecutor(policy, sleep=sleep)

    with pytest.raises(httpx.UnsupportedProtocol):
        await executor.execute(operation)

    operation.assert_awaited_once()
    sleep.assert_not_awaited()


@pytest.mark.unit
async def test_retry_after_is_respected(
    policy: RetryPolicy,
) -> None:
    sleep = AsyncMock()
    operation = AsyncMock(
        side_effect=[
            httpx.Response(
                429,
                headers={"Retry-After": "10"},
            ),
            httpx.Response(201),
        ],
    )

    executor = RetryExecutor(policy, sleep=sleep)
    result = await executor.execute(operation)

    assert result.attempts == 2

    sleep.assert_awaited_once_with(10.0)


@pytest.mark.unit
async def test_retry_after_exceeds_max_delay(
    policy: RetryPolicy,
) -> None:
    sleep = AsyncMock()
    operation = AsyncMock(
        return_value=httpx.Response(
            429,
            headers={"Retry-After": "120"},
        ),
    )

    executor = RetryExecutor(policy, sleep=sleep)
    result = await executor.execute(operation)

    assert result.response.status_code == 429
    assert result.attempts == 1

    operation.assert_awaited_once()
    sleep.assert_not_awaited()


@pytest.mark.unit
async def test_invalid_retry_after_uses_backoff(
    policy: RetryPolicy,
) -> None:
    sleep = AsyncMock()
    operation = AsyncMock(
        side_effect=[
            httpx.Response(
                429,
                headers={"Retry-After": "invalid"},
            ),
            httpx.Response(201),
        ],
    )

    executor = RetryExecutor(policy, sleep=sleep)

    with patch.object(
        executor,
        "calculate_delay",
        return_value=0.5,
    ):
        result = await executor.execute(operation)

    assert result.attempts == 2

    sleep.assert_awaited_once_with(0.5)


@pytest.mark.unit
async def test_backoff_greater_than_retry_after(
    policy: RetryPolicy,
) -> None:
    sleep = AsyncMock()
    operation = AsyncMock(
        side_effect=[
            httpx.Response(
                429,
                headers={"Retry-After": "0"},
            ),
            httpx.Response(201),
        ],
    )

    executor = RetryExecutor(policy, sleep=sleep)

    with patch.object(
        executor,
        "calculate_delay",
        return_value=0.5,
    ):
        await executor.execute(operation)

    sleep.assert_awaited_once_with(0.5)


@pytest.mark.unit
async def test_single_attempt_policy() -> None:
    sleep = AsyncMock()
    operation = AsyncMock(
        return_value=httpx.Response(503),
    )

    policy = RetryPolicy(
        max_attempts=1,
        base_delay=1.0,
        max_delay=30.0,
    )

    executor = RetryExecutor(policy, sleep=sleep)
    result = await executor.execute(operation)

    assert result.attempts == 1
    assert result.retries == 0

    operation.assert_awaited_once()
    sleep.assert_not_awaited()


@pytest.mark.unit
async def test_operation_cancellation(
    policy: RetryPolicy,
) -> None:
    sleep = AsyncMock()
    operation = AsyncMock(
        side_effect=asyncio.CancelledError(),
    )

    executor = RetryExecutor(policy, sleep=sleep)

    with pytest.raises(asyncio.CancelledError):
        await executor.execute(operation)

    operation.assert_awaited_once()
    sleep.assert_not_awaited()


@pytest.mark.unit
async def test_backoff_cancellation(
    policy: RetryPolicy,
) -> None:
    sleep = AsyncMock(
        side_effect=asyncio.CancelledError(),
    )
    operation = AsyncMock(
        return_value=httpx.Response(503),
    )

    executor = RetryExecutor(policy, sleep=sleep)

    with pytest.raises(asyncio.CancelledError):
        await executor.execute(operation)

    operation.assert_awaited_once()
    sleep.assert_awaited_once()


@pytest.mark.unit
async def test_measurement_payload_preserved_across_retries(
    policy: RetryPolicy,
) -> None:
    from smart_farm_simulator.http.client import SmartFarmClient
    from smart_farm_simulator.serialization.payloads import (
        MeasurementPayload,
    )

    payload: MeasurementPayload = {
        "cow_id": "3321b86f-3afb-4971-a773-3ae7c62bafec",
        "sensor_id": "77a60975-bbd5-481f-b509-98480b70c9fd",
        "measured_at": "2024-07-10T10:00:00+00:00",
        "value": 450.5,
    }

    original = payload.copy()
    requests: list[bytes] = []
    sleep = AsyncMock()

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request.content)

        if len(requests) == 1:
            raise httpx.ReadTimeout(
                "Response lost after persistence",
                request=request,
            )

        return httpx.Response(200)

    settings = SimulatorSettings()
    executor = RetryExecutor(policy, sleep=sleep)

    async with SmartFarmClient(
        settings,
        transport=httpx.MockTransport(handler),
    ) as client:
        result = await executor.execute(lambda: client.submit_measurement(payload))

    assert result.response.status_code == 200
    assert result.attempts == 2
    assert len(requests) == 2
    assert requests[0] == requests[1]
    assert payload == original

    sleep.assert_awaited_once()
