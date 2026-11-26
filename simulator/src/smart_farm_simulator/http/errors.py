"""HTTP response and transport error classification."""

from enum import StrEnum

import httpx


class ResponseCategory(StrEnum):
    """Classify HTTP responses for ingestion processing."""

    SUCCESS = "success"
    RETRYABLE_ERROR = "retryable_error"
    VALIDATION_ERROR = "validation_error"
    CONFLICT = "conflict"
    NOT_FOUND = "not_found"
    PERMANENT_ERROR = "permanent_error"


RETRYABLE_STATUS_CODES: frozenset[int] = frozenset(
    {
        408,
        429,
        500,
        502,
        503,
        504,
    }
)


RETRYABLE_TRANSPORT_ERRORS: tuple[type[httpx.RequestError], ...] = (
    httpx.TimeoutException,
    httpx.NetworkError,
    httpx.RemoteProtocolError,
)


def classify_response(
    response: httpx.Response,
) -> ResponseCategory:
    """Classify an HTTP response."""
    status_code = response.status_code

    if response.is_success:
        return ResponseCategory.SUCCESS

    if status_code in RETRYABLE_STATUS_CODES:
        return ResponseCategory.RETRYABLE_ERROR

    if status_code in {400, 422}:
        return ResponseCategory.VALIDATION_ERROR

    if status_code == 409:
        return ResponseCategory.CONFLICT

    if status_code == 404:
        return ResponseCategory.NOT_FOUND

    return ResponseCategory.PERMANENT_ERROR


def is_retryable_exception(
    error: httpx.RequestError,
) -> bool:
    """Determine whether a transport exception can be retried."""
    return isinstance(
        error,
        RETRYABLE_TRANSPORT_ERRORS,
    )
