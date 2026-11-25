# Cow API Endpoints

## Overview

The Cow API provides REST endpoints for cow registration
and retrieval, including the latest sensor measurement.

## Endpoints

POST /cows/{cow_id}

Registers a cow using idempotent semantics.

Request fields:

- name: non-empty string, maximum 255 characters.
- birthdate: valid date, not in the future.

The cow identifier must be a valid UUID.

HTTP responses:

- 201: New cow registered.
- 200: Identical cow already registered.
- 409: Existing identifier with conflicting data.
- 422: Invalid request data or identifier.

GET /cows/{cow_id}

Returns cow details and the latest sensor measurement.

HTTP responses:

- 200: Cow successfully retrieved.
- 404: Cow does not exist.
- 422: Invalid identifier.

## Latest Measurement

The latest measurement contains:

- Measurement identifier.
- Cow identifier.
- Sensor identifier.
- Measurement timestamp.
- Measurement value.
- Sensor unit.
- Ingestion timestamp.

If no measurement exists, latest_measurement is null.

Measurements are ordered by measurement timestamp,
with the internal identifier used as a tie-breaker.

## Architecture

The API follows the existing layered architecture:

    API Router -> Service -> Repository -> PostgreSQL

Pydantic handles request validation and response
serialization.

Database sessions are injected through FastAPI
dependencies.

## Exception Handling

Centralized exception handlers translate domain
exceptions into HTTP responses.

- EntityNotFoundError: HTTP 404.
- ConflictError: HTTP 409.
- InvalidMeasurementError: HTTP 422.

Unexpected exceptions use the default FastAPI behavior.

## Idempotency

Cow registration uses atomic PostgreSQL insertion.

RegistrationResult indicates whether a new entity
was created or an existing entity was returned.

Existing records are not overwritten.

## API Documentation

Interactive Swagger documentation:

    http://localhost:8000/docs

OpenAPI specification:

    http://localhost:8000/openapi.json

## Testing

The implementation adds:

- 14 endpoint unit tests.
- 6 exception handler unit tests.
- Automated HTTP integration validation.

Unit tests use HTTPX ASGITransport and dependency
overrides without requiring database connectivity.

Integration tests execute real HTTP requests against
the running API and PostgreSQL.

Run integration validation:

    docker compose exec -T api python - < scripts/validate_cow_api.py

Temporary integration records are removed after execution.

## Quality Metrics

At the completion of Task 23:

- 146 passing unit tests.
- 100 percent application code coverage.
- 100 percent branch coverage.
- Zero test warnings.
- Ruff and Mypy strict validation passed.
- HTTP integration validation passed.

## Continuous Integration

The infrastructure integration job executes the
Cow API validation script against PostgreSQL.

