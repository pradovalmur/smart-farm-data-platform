"""Unit tests for HTTP domain exception handlers."""

import json
from unittest.mock import MagicMock

import pytest
from fastapi import Request

from smart_farm.api.exception_handlers import (
    conflict_handler,
    invalid_measurement_handler,
    not_found_handler,
)
from smart_farm.core.exceptions import (
    CowConflictError,
    CowNotFoundError,
    InvalidMeasurementError,
    MeasurementConflictError,
    SensorConflictError,
    SensorNotFoundError,
)


@pytest.mark.parametrize(
    "exception",
    [
        CowNotFoundError("Cow not found"),
        SensorNotFoundError("Sensor not found"),
    ],
)
async def test_not_found_handler(exception: Exception) -> None:
    request = MagicMock(spec=Request)

    response = await not_found_handler(request, exception)

    assert response.status_code == 404
    assert json.loads(bytes(response.body)) == {"detail": str(exception)}


@pytest.mark.parametrize(
    "exception",
    [
        CowConflictError("Cow conflict"),
        SensorConflictError("Sensor conflict"),
        MeasurementConflictError("Measurement conflict"),
    ],
)
async def test_conflict_handler(exception: Exception) -> None:
    request = MagicMock(spec=Request)

    response = await conflict_handler(request, exception)

    assert response.status_code == 409
    assert json.loads(bytes(response.body)) == {"detail": str(exception)}


async def test_invalid_measurement_handler() -> None:
    request = MagicMock(spec=Request)
    exception = InvalidMeasurementError("Invalid weight")

    response = await invalid_measurement_handler(
        request,
        exception,
    )

    assert response.status_code == 422
    assert json.loads(bytes(response.body)) == {"detail": "Invalid weight"}
