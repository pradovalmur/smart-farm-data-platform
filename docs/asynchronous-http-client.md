# Asynchronous HTTP Client

## Overview

The standalone simulator uses HTTPX AsyncClient to communicate
with the Smart Farm REST API.

The client is independent from the Smart Farm application
package and does not require database connectivity.

## Features

- Asynchronous HTTP communication.
- Connection pooling and reuse.
- Configurable connection limits.
- Configurable HTTP timeouts.
- API liveness and readiness checks.
- Asynchronous context manager.
- Automatic connection cleanup.
- Injectable transport for unit testing.

## Configuration

| Variable | Default |
|---|---|
| API_BASE_URL | http://localhost:8000 |
| HTTP_TIMEOUT | 30 seconds |
| HTTP_CONNECT_TIMEOUT | 5 seconds |
| INGESTION_CONCURRENCY | 20 |

The maximum number of connections and keep-alive connections
is derived from INGESTION_CONCURRENCY.

Keep-alive expiry is configured to 30 seconds.

HTTP_TIMEOUT applies to read, write and pool timeouts.
HTTP_CONNECT_TIMEOUT controls connection establishment.

## Supported Operations

| Method | HTTP endpoint |
|---|---|
| check_liveness | GET /health/live |
| check_readiness | GET /health/ready |
| register_cow | POST /cows/{cow_id} |
| register_sensor | POST /sensors/{sensor_id} |
| submit_measurement | POST /measurements |
| get_cow | GET /cows/{cow_id} |
| get_sensor | GET /sensors/{sensor_id} |

## Connection Lifecycle

A single client instance should be reused throughout
the ingestion process.

The asynchronous context manager releases HTTP resources
after successful execution or exceptions.

## Response Handling

Registration, retrieval and measurement methods return
the original HTTPX response without classifying errors.

Health check methods raise HTTPStatusError when
the response is unsuccessful.

Transport exceptions are propagated to the caller.

Automatic redirects are disabled.

Retry policies will be implemented in Task 45.

## Concurrency

Connection pooling limits active HTTP connections.

Bounded asynchronous task creation will be implemented
separately in Task 47.

## Validation

- 41 HTTP client unit tests.
- 14 new configuration tests.
- 127 total simulator tests.
- 190 Smart Farm tests.
- 100 percent simulator statement coverage.
- 100 percent simulator branch coverage.
- Ruff and Mypy passed.

Real API validation confirmed:

- Successful liveness and readiness checks.
- 20 concurrent HTTP requests.
- Successful client shutdown.

Unit tests use HTTPX MockTransport and do not require
running Docker infrastructure.
