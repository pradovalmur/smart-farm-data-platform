# Sensor API Endpoints

## Overview

The Sensor API provides REST endpoints for registering
and retrieving sensor entities.

## Supported Units

- kg: Cow weight measurements.
- L: Milk production measurements.

Units are case-sensitive.

## Endpoints

### POST /sensors/{sensor_id}

Registers a sensor using idempotent semantics.

The sensor identifier must be a valid UUID.

Example request:

    {"unit": "kg"}

HTTP responses:

- 201: New sensor registered.
- 200: Identical sensor already registered.
- 409: Existing identifier with conflicting unit.
- 422: Invalid request data or identifier.

### GET /sensors/{sensor_id}

Retrieves an existing sensor and its measurement unit.

HTTP responses:

- 200: Sensor successfully retrieved.
- 404: Sensor does not exist.
- 422: Invalid identifier.

## Architecture

The implementation follows the existing layered architecture:

    API Router -> Service -> Repository -> PostgreSQL

It reuses:

- Pydantic request and response schemas.
- FastAPI database session dependencies.
- Centralized exception handlers.
- RegistrationResult for idempotent registration.
- Atomic PostgreSQL insertion.

No additional database migrations are required.

## Idempotency

Repeated registration with the same UUID and unit
returns the existing sensor without creating duplicates.

Registration with a different unit returns HTTP 409
and preserves the original record.

## Testing

The implementation adds:

- 18 endpoint unit tests.
- 2 SensorService unit tests.
- Automated HTTP integration validation.

Integration tests verify:

- Weight and milk sensor registration.
- Idempotent registration.
- Conflicting registration.
- Sensor retrieval.
- Invalid identifiers and request payloads.
- PostgreSQL persistence.
- Temporary record cleanup.

Run integration validation:

    docker compose exec -T api python - < scripts/validate_sensor_api.py

The integration script uses the Python standard library
and does not require additional runtime dependencies.

## Quality Metrics

At the completion of Task 24:

- 166 passing unit tests.
- 100 percent application code coverage.
- 100 percent branch coverage.
- Ruff and Mypy strict validation passed.
- PostgreSQL HTTP integration validation passed.

## Continuous Integration

The infrastructure integration job automatically executes
the sensor API validation script against PostgreSQL.

## API Documentation

Swagger UI:

    http://localhost:8000/docs

OpenAPI specification:

    http://localhost:8000/openapi.json
