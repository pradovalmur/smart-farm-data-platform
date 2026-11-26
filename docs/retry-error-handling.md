# Retry Policies and Error Handling

## Overview

The simulator implements an independent asynchronous retry
layer to handle temporary HTTP and transport failures.

The RetryExecutor is decoupled from SmartFarmClient and
can execute idempotent asynchronous HTTP operations.

## Components

- errors.py: HTTP response and transport error classification.
- retry.py: Retry policy, execution, backoff and retry results.

## Configuration

| Variable | Default | Allowed range |
|---|---:|---|
| RETRY_MAX_ATTEMPTS | 4 | 1-10 |
| RETRY_BASE_DELAY | 1 second | Greater than 0, up to 300 |
| RETRY_MAX_DELAY | 30 seconds | Greater than 0, up to 300 |

The maximum attempt count includes the initial request.

The default policy allows one initial request and
up to three retries.

## HTTP Response Classification

| Category | HTTP status codes |
|---|---|
| Success | 2xx |
| Retryable error | 408, 429, 500, 502, 503, 504 |
| Validation error | 400, 422 |
| Conflict | 409 |
| Not found | 404 |
| Permanent error | Other non-success responses |

Permanent errors are returned without retrying.

## Transport Error Classification

Retryable transport errors include:

- Connection failures.
- Read and write failures.
- Connection, read, write and pool timeouts.
- Remote protocol failures.

Non-retryable transport exceptions are propagated immediately.

## Exponential Backoff

The retry executor implements capped exponential backoff
with full jitter.

The maximum delay is calculated using:

    min(max_delay, base_delay * 2 ** (attempt - 1))

The actual delay is randomly selected between zero
and the calculated maximum.

Asynchronous sleeping prevents blocking the event loop.

## Retry-After

The Retry-After header supports:

- Delay expressed in seconds.
- HTTP date format.

When present and valid, the delay respects both the
server-provided interval and the calculated backoff.

Invalid headers fall back to exponential backoff.

If Retry-After exceeds the configured maximum delay,
the operation returns its current response without
issuing another request.

## Retry Results

RetryResult exposes:

- Final HTTP response.
- Response classification.
- Total attempts.
- Number of retries.

When retryable HTTP responses exhaust the configured
attempt count, the final response is returned.

When retryable transport exceptions exhaust the attempt
count, RetryExhaustedError is raised with the original
exception and total attempt count.

## Idempotency

Retry operations must preserve the original payload.

The Smart Farm API supports idempotent registration and
measurement submission.

Unit tests verify that repeated measurement requests
contain identical serialized payloads.

Database-level retry behavior will be complemented by
end-to-end integration tests.

## Cancellation

Asynchronous cancellation is propagated to the caller
without additional retries.

Cancellation during backoff also terminates execution.

## Validation

- 32 HTTP error classification tests.
- 46 retry execution tests.
- 20 new configuration tests.
- 98 new tests in total.
- 225 total simulator tests.
- 190 Smart Farm tests.
- 415 total automated tests.
- 100 percent simulator statement coverage.
- 100 percent simulator branch coverage.
- Ruff and Mypy passed.

## Next Steps

The retry executor will be explicitly consumed by
the registration and measurement ingestion services.

No implicit retries are introduced into SmartFarmClient.
