# Measurement API Endpoints

## Overview

The Measurement API receives individual sensor measurements,
validates their contents and persists valid records in PostgreSQL.

## Endpoint

### POST /measurements

Example request:

    {
      "cow_id": "00000000-0000-4000-8000-000000000001",
      "sensor_id": "00000000-0000-4000-8000-000000000002",
      "measured_at": "2024-07-10T12:00:00Z",
      "value": 450.5
    }

HTTP responses:

- 201: New measurement registered.
- 200: Identical measurement already registered.
- 404: Cow or sensor does not exist.
- 409: Existing measurement with conflicting value.
- 422: Invalid measurement or request payload.

## Data Validation

- Cow and sensor identifiers must be valid UUIDs.
- Both referenced entities must exist.
- Measurement timestamps must include timezone information.
- Timestamps are normalized to UTC.
- Values must be finite numeric values.
- Negative and null values are rejected.
- Zero weight measurements are rejected.
- Zero milk production measurements are accepted.
- Unexpected request fields are rejected.

Invalid measurements are not persisted.

## Idempotency

The natural measurement key consists of:

- cow_id
- sensor_id
- measured_at

Identical measurements return HTTP 200 without creating
duplicate records or changing the original ingestion timestamp.

Measurements with the same natural key but different values
return HTTP 409.

PostgreSQL unique constraints and atomic insertion guarantee
idempotency under concurrent registration.

## Event Time and Ingestion Time

measured_at represents the original sensor event timestamp.

ingested_at represents the time the measurement was persisted.

Latest measurement retrieval uses event time rather than
ingestion time, supporting historical and out-of-order events.

## Architecture

    API Router -> Service -> Repository -> PostgreSQL

The implementation reuses:

- Pydantic request and response schemas.
- FastAPI database session dependencies.
- Centralized exception handlers.
- RegistrationResult.
- Existing repositories and database constraints.

No additional database migrations are required.

## External Clients

Sensors and external simulators communicate exclusively
through HTTP APIs.

The recommended registration sequence is:

1. Register cows.
2. Register sensors.
3. Submit individual measurements.

External clients do not require direct database access.

## Testing

The implementation adds:

- 22 measurement endpoint unit tests.
- 2 MeasurementService unit tests.
- Automated PostgreSQL HTTP integration validation.

Integration tests verify:

- Entity registration through HTTP.
- Weight and milk measurement ingestion.
- Input and business rule validation.
- Idempotent registration.
- Conflicting measurement rejection.
- Timezone normalization.
- Out-of-order event ingestion.
- Concurrent measurement registration.
- PostgreSQL persistence.
- Temporary record cleanup.

The concurrency test sends 20 identical requests using
10 workers and expects one HTTP 201 response and
19 HTTP 200 responses.

Run integration validation:

    docker compose exec -T api python - < scripts/validate_measurement_api.py

## Quality Metrics

At the completion of Task 25:

- 190 passing unit tests.
- 100 percent application code coverage.
- 100 percent branch coverage.
- Zero test warnings.
- Ruff and Mypy strict validation passed.
- PostgreSQL HTTP integration validation passed.

## Continuous Integration

The infrastructure integration job automatically executes
the measurement API validation script against PostgreSQL.

## API Documentation

Swagger UI:

    http://localhost:8000/docs

OpenAPI specification:

    http://localhost:8000/openapi.json
