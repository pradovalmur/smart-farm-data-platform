"""Unit tests for the asynchronous Smart Farm HTTP client."""

import asyncio
import json
from pathlib import Path

import httpx
import pytest
from pydantic import HttpUrl

from smart_farm_simulator.config import SimulatorSettings
from smart_farm_simulator.http.client import SmartFarmClient
from smart_farm_simulator.serialization.payloads import (
    CowRegistration,
    MeasurementPayload,
    SensorRegistration,
)

COW_ID = "3321b86f-3afb-4971-a773-3ae7c62bafec"
SENSOR_ID = "77a60975-bbd5-481f-b509-98480b70c9fd"


@pytest.fixture
def settings(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> SimulatorSettings:
    """Return isolated HTTP client settings."""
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
        http_timeout=30.0,
        http_connect_timeout=5.0,
        ingestion_concurrency=20,
    )


@pytest.fixture
def cow_registration() -> CowRegistration:
    return CowRegistration(
        cow_id=COW_ID,
        payload={
            "name": "Bella",
            "birthdate": "2020-01-09",
        },
    )


@pytest.fixture
def sensor_registration() -> SensorRegistration:
    return SensorRegistration(
        sensor_id=SENSOR_ID,
        payload={"unit": "kg"},
    )


@pytest.fixture
def measurement_payload() -> MeasurementPayload:
    return {
        "cow_id": COW_ID,
        "sensor_id": SENSOR_ID,
        "measured_at": "2024-07-10T10:00:00+00:00",
        "value": 450.5,
    }


@pytest.mark.unit
async def test_client_lifecycle(
    settings: SimulatorSettings,
) -> None:
    client = SmartFarmClient(settings)

    assert not client.is_closed

    async with client:
        assert not client.is_closed

    assert client.is_closed


@pytest.mark.unit
async def test_explicit_close(
    settings: SimulatorSettings,
) -> None:
    client = SmartFarmClient(settings)

    await client.aclose()

    assert client.is_closed


@pytest.mark.unit
async def test_close_after_exception(
    settings: SimulatorSettings,
) -> None:
    client = SmartFarmClient(settings)

    with pytest.raises(RuntimeError, match="Simulated failure"):
        async with client:
            raise RuntimeError("Simulated failure")

    assert client.is_closed


@pytest.mark.unit
async def test_liveness(
    settings: SimulatorSettings,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url.path == "/health/live"

        return httpx.Response(
            200,
            json={"status": "healthy"},
        )

    async with SmartFarmClient(
        settings,
        transport=httpx.MockTransport(handler),
    ) as client:
        response = await client.check_liveness()

    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


@pytest.mark.unit
async def test_readiness(
    settings: SimulatorSettings,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url.path == "/health/ready"

        return httpx.Response(
            200,
            json={
                "status": "ready",
                "database": "available",
            },
        )

    async with SmartFarmClient(
        settings,
        transport=httpx.MockTransport(handler),
    ) as client:
        response = await client.check_readiness()

    assert response.status_code == 200
    assert response.json()["database"] == "available"


@pytest.mark.unit
async def test_readiness_unavailable(
    settings: SimulatorSettings,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            503,
            json={
                "status": "not_ready",
                "database": "unavailable",
            },
        )

    async with SmartFarmClient(
        settings,
        transport=httpx.MockTransport(handler),
    ) as client:
        with pytest.raises(httpx.HTTPStatusError) as error:
            await client.check_readiness()

    assert error.value.response.status_code == 503


@pytest.mark.unit
async def test_liveness_failure(
    settings: SimulatorSettings,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500)

    async with SmartFarmClient(
        settings,
        transport=httpx.MockTransport(handler),
    ) as client:
        with pytest.raises(httpx.HTTPStatusError) as error:
            await client.check_liveness()

    assert error.value.response.status_code == 500


@pytest.mark.unit
@pytest.mark.parametrize("status_code", [201, 200, 409, 422])
async def test_register_cow(
    settings: SimulatorSettings,
    cow_registration: CowRegistration,
    status_code: int,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        assert request.url.path == f"/cows/{COW_ID}"
        assert json.loads(request.content) == cow_registration.payload

        return httpx.Response(status_code)

    async with SmartFarmClient(
        settings,
        transport=httpx.MockTransport(handler),
    ) as client:
        response = await client.register_cow(cow_registration)

    assert response.status_code == status_code


@pytest.mark.unit
@pytest.mark.parametrize("status_code", [201, 200, 409, 422])
async def test_register_sensor(
    settings: SimulatorSettings,
    sensor_registration: SensorRegistration,
    status_code: int,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        assert request.url.path == f"/sensors/{SENSOR_ID}"
        assert json.loads(request.content) == sensor_registration.payload

        return httpx.Response(status_code)

    async with SmartFarmClient(
        settings,
        transport=httpx.MockTransport(handler),
    ) as client:
        response = await client.register_sensor(sensor_registration)

    assert response.status_code == status_code


@pytest.mark.unit
@pytest.mark.parametrize(
    "status_code",
    [201, 200, 400, 404, 409, 422, 429, 500, 503],
)
async def test_submit_measurement(
    settings: SimulatorSettings,
    measurement_payload: MeasurementPayload,
    status_code: int,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        assert request.url.path == "/measurements"
        assert json.loads(request.content) == measurement_payload

        return httpx.Response(status_code)

    async with SmartFarmClient(
        settings,
        transport=httpx.MockTransport(handler),
    ) as client:
        response = await client.submit_measurement(measurement_payload)

    assert response.status_code == status_code


@pytest.mark.unit
@pytest.mark.parametrize("value", [None, -10.0, 0.0])
async def test_preserve_measurement_values(
    settings: SimulatorSettings,
    measurement_payload: MeasurementPayload,
    value: float | None,
) -> None:
    measurement_payload["value"] = value

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)

        assert payload["value"] == value

        return httpx.Response(422)

    async with SmartFarmClient(
        settings,
        transport=httpx.MockTransport(handler),
    ) as client:
        response = await client.submit_measurement(measurement_payload)

    assert response.status_code == 422


@pytest.mark.unit
@pytest.mark.parametrize("status_code", [200, 404])
async def test_get_cow(
    settings: SimulatorSettings,
    status_code: int,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url.path == f"/cows/{COW_ID}"

        return httpx.Response(status_code)

    async with SmartFarmClient(
        settings,
        transport=httpx.MockTransport(handler),
    ) as client:
        response = await client.get_cow(COW_ID)

    assert response.status_code == status_code


@pytest.mark.unit
@pytest.mark.parametrize("status_code", [200, 404])
async def test_get_sensor(
    settings: SimulatorSettings,
    status_code: int,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url.path == f"/sensors/{SENSOR_ID}"

        return httpx.Response(status_code)

    async with SmartFarmClient(
        settings,
        transport=httpx.MockTransport(handler),
    ) as client:
        response = await client.get_sensor(SENSOR_ID)

    assert response.status_code == status_code


@pytest.mark.unit
async def test_request_headers(
    settings: SimulatorSettings,
    measurement_payload: MeasurementPayload,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["accept"] == "application/json"

        assert request.headers["user-agent"] == ("smart-farm-simulator/0.1.0")

        assert request.headers["content-type"] == "application/json"

        return httpx.Response(201)

    async with SmartFarmClient(
        settings,
        transport=httpx.MockTransport(handler),
    ) as client:
        response = await client.submit_measurement(measurement_payload)

    assert response.status_code == 201


@pytest.mark.unit
async def test_timeout_configuration(
    settings: SimulatorSettings,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.extensions["timeout"] == {
            "connect": 5.0,
            "read": 30.0,
            "write": 30.0,
            "pool": 30.0,
        }

        return httpx.Response(200)

    async with SmartFarmClient(
        settings,
        transport=httpx.MockTransport(handler),
    ) as client:
        await client.check_readiness()


@pytest.mark.unit
@pytest.mark.parametrize(
    "exception_type",
    [
        httpx.ConnectError,
        httpx.ConnectTimeout,
        httpx.ReadTimeout,
        httpx.WriteTimeout,
        httpx.PoolTimeout,
        httpx.RemoteProtocolError,
    ],
)
async def test_transport_failure(
    settings: SimulatorSettings,
    measurement_payload: MeasurementPayload,
    exception_type: type[httpx.RequestError],
) -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls

        calls += 1

        raise exception_type(
            "Simulated transport failure",
            request=request,
        )

    async with SmartFarmClient(
        settings,
        transport=httpx.MockTransport(handler),
    ) as client:
        with pytest.raises(exception_type):
            await client.submit_measurement(measurement_payload)

    assert calls == 1


@pytest.mark.unit
async def test_redirect_is_not_followed(
    settings: SimulatorSettings,
    measurement_payload: MeasurementPayload,
) -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls

        calls += 1

        return httpx.Response(
            307,
            headers={"Location": "/other"},
        )

    async with SmartFarmClient(
        settings,
        transport=httpx.MockTransport(handler),
    ) as client:
        response = await client.submit_measurement(measurement_payload)

    assert response.status_code == 307
    assert calls == 1


@pytest.mark.unit
async def test_concurrent_requests(
    settings: SimulatorSettings,
    measurement_payload: MeasurementPayload,
) -> None:
    calls = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls

        calls += 1

        await asyncio.sleep(0)

        return httpx.Response(201)

    async with SmartFarmClient(
        settings,
        transport=httpx.MockTransport(handler),
    ) as client:
        responses = await asyncio.gather(
            *[client.submit_measurement(measurement_payload) for _ in range(20)]
        )

    assert calls == 20
    assert len(responses) == 20
    assert all(response.status_code == 201 for response in responses)
