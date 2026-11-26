"""Asynchronous HTTP client for the Smart Farm API."""

from types import TracebackType
from typing import Self

import httpx

from smart_farm_simulator.config import SimulatorSettings
from smart_farm_simulator.serialization.payloads import (
    CowRegistration,
    MeasurementPayload,
    SensorRegistration,
)


class SmartFarmClient:
    """Manage asynchronous communication with Smart Farm."""

    def __init__(
        self,
        settings: SimulatorSettings,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._client = httpx.AsyncClient(
            base_url=str(settings.api_base_url),
            timeout=httpx.Timeout(
                timeout=settings.http_timeout,
                connect=settings.http_connect_timeout,
            ),
            limits=httpx.Limits(
                max_connections=settings.ingestion_concurrency,
                max_keepalive_connections=(settings.ingestion_concurrency),
                keepalive_expiry=30.0,
            ),
            headers={
                "Accept": "application/json",
                "User-Agent": "smart-farm-simulator/0.1.0",
            },
            follow_redirects=False,
            transport=transport,
        )

    async def __aenter__(self) -> Self:
        """Open the asynchronous HTTP client."""
        await self._client.__aenter__()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Release HTTP resources."""
        await self.aclose()

    @property
    def is_closed(self) -> bool:
        """Return whether the HTTP client is closed."""
        return self._client.is_closed

    async def aclose(self) -> None:
        """Close all HTTP connections."""
        await self._client.aclose()

    async def check_liveness(self) -> httpx.Response:
        """Check whether the API process is running."""
        response = await self._client.get("/health/live")
        response.raise_for_status()
        return response

    async def check_readiness(self) -> httpx.Response:
        """Check whether the API is ready to receive data."""
        response = await self._client.get("/health/ready")
        response.raise_for_status()
        return response

    async def register_cow(
        self,
        registration: CowRegistration,
    ) -> httpx.Response:
        """Submit a cow registration."""
        return await self._client.post(
            f"/cows/{registration.cow_id}",
            json=registration.payload,
        )

    async def register_sensor(
        self,
        registration: SensorRegistration,
    ) -> httpx.Response:
        """Submit a sensor registration."""
        return await self._client.post(
            f"/sensors/{registration.sensor_id}",
            json=registration.payload,
        )

    async def submit_measurement(
        self,
        payload: MeasurementPayload,
    ) -> httpx.Response:
        """Submit an individual sensor measurement."""
        return await self._client.post(
            "/measurements",
            json=payload,
        )

    async def get_cow(
        self,
        cow_id: str,
    ) -> httpx.Response:
        """Retrieve a cow and its latest measurement."""
        return await self._client.get(f"/cows/{cow_id}")

    async def get_sensor(
        self,
        sensor_id: str,
    ) -> httpx.Response:
        """Retrieve sensor information."""
        return await self._client.get(f"/sensors/{sensor_id}")
