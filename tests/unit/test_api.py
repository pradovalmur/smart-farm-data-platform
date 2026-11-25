"""API health endpoint tests."""

import pytest
from httpx import ASGITransport, AsyncClient

from smart_farm.api.main import app


@pytest.mark.unit
async def test_liveness() -> None:
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        response = await client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}
