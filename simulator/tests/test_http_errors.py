"""Unit tests for HTTP error classification."""

import httpx
import pytest

from smart_farm_simulator.http.errors import (
    ResponseCategory,
    classify_response,
    is_retryable_exception,
)


@pytest.mark.unit
@pytest.mark.parametrize(
    ("status_code", "expected"),
    [
        (200, ResponseCategory.SUCCESS),
        (201, ResponseCategory.SUCCESS),
        (204, ResponseCategory.SUCCESS),
        (400, ResponseCategory.VALIDATION_ERROR),
        (401, ResponseCategory.PERMANENT_ERROR),
        (403, ResponseCategory.PERMANENT_ERROR),
        (404, ResponseCategory.NOT_FOUND),
        (405, ResponseCategory.PERMANENT_ERROR),
        (408, ResponseCategory.RETRYABLE_ERROR),
        (409, ResponseCategory.CONFLICT),
        (422, ResponseCategory.VALIDATION_ERROR),
        (429, ResponseCategory.RETRYABLE_ERROR),
        (500, ResponseCategory.RETRYABLE_ERROR),
        (501, ResponseCategory.PERMANENT_ERROR),
        (502, ResponseCategory.RETRYABLE_ERROR),
        (503, ResponseCategory.RETRYABLE_ERROR),
        (504, ResponseCategory.RETRYABLE_ERROR),
        (301, ResponseCategory.PERMANENT_ERROR),
        (307, ResponseCategory.PERMANENT_ERROR),
    ],
)
def test_classify_response(
    status_code: int,
    expected: ResponseCategory,
) -> None:
    response = httpx.Response(status_code)

    assert classify_response(response) == expected


@pytest.mark.unit
@pytest.mark.parametrize(
    "error_type",
    [
        httpx.ConnectError,
        httpx.ReadError,
        httpx.WriteError,
        httpx.CloseError,
        httpx.ConnectTimeout,
        httpx.ReadTimeout,
        httpx.WriteTimeout,
        httpx.PoolTimeout,
        httpx.RemoteProtocolError,
    ],
)
def test_retryable_exception(
    error_type: type[httpx.RequestError],
) -> None:
    error = error_type("Simulated failure")

    assert is_retryable_exception(error)


@pytest.mark.unit
@pytest.mark.parametrize(
    "error_type",
    [
        httpx.UnsupportedProtocol,
        httpx.LocalProtocolError,
        httpx.TooManyRedirects,
        httpx.DecodingError,
    ],
)
def test_non_retryable_exception(
    error_type: type[httpx.RequestError],
) -> None:
    error = error_type("Simulated failure")

    assert not is_retryable_exception(error)
