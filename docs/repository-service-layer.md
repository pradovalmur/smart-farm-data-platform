# Repository and Service Layer

## Architecture

The application separates data persistence from
business logic through two independent layers.

Request processing flow:

    API -> Pydantic -> Service -> Repository -> PostgreSQL

## Repository Layer

The repository layer manages SQLAlchemy database operations.

Implemented repositories:

- CowRepository
- SensorRepository
- MeasurementRepository

Responsibilities:

- Entity retrieval.
- Atomic record insertion.
- Measurement natural key lookup.
- Latest measurement retrieval.

Repositories do not commit or roll back transactions.

## Service Layer

The service layer manages business rules and transactions.

Implemented services:

- CowService
- SensorService
- MeasurementService

Services are independent of FastAPI and HTTP status codes.

## Transaction Management

Write operations are committed by the service layer.

Failed write operations trigger a rollback before
propagating the original exception.

Each concurrent operation uses an independent
SQLAlchemy session.

## Idempotency

Cow and sensor registrations are idempotent.

Existing identifiers with identical data return
the existing entity.

Existing identifiers with different data raise
a domain conflict exception.

Measurements use the following natural key:

- sensor_id
- cow_id
- measured_at

Atomic insertion uses PostgreSQL ON CONFLICT DO NOTHING.

Identical measurements return the original record.
Conflicting measurements are rejected.

Existing records are never silently overwritten.

The implementation assumes PostgreSQL READ COMMITTED
transaction isolation.

## Business Rules

- Measurements require an existing cow and sensor.
- Zero weight measurements are rejected.
- Zero milk production measurements are accepted.
- Invalid field values are rejected by Pydantic.
- Duplicate measurements are handled idempotently.
- Conflicting measurements are rejected.

## Domain Exceptions

Domain exceptions are independent of HTTP concerns.

Implemented exceptions:

- DomainError
- EntityNotFoundError
- CowNotFoundError
- SensorNotFoundError
- ConflictError
- CowConflictError
- SensorConflictError
- MeasurementConflictError
- InvalidMeasurementError

HTTP exception mapping will be implemented in the API layer.

## Testing

Unit tests validate repository SQL construction,
business rules, transaction management and error handling.

Integration tests validate actual PostgreSQL operations.

Run service integration validation:

    docker compose exec -T api python - < scripts/validate_services.py

Concurrency validation uses 20 identical operations
distributed across 10 worker threads.

The test confirmed that all operations returned the
same measurement identifier and exactly one record
was persisted for the concurrent natural key.

Integration test records are removed after execution.

This is a functional concurrency test, not a
performance or load benchmark.

## Quality Metrics

At the completion of Task 22:

- 126 passing unit tests.
- 100 percent application code coverage.
- 100 percent branch coverage.
- Ruff and Mypy strict validation passed.
- PostgreSQL service integration passed.
- Functional concurrency validation passed.

## Continuous Integration

The infrastructure integration job executes service
validation against a real PostgreSQL instance.

Repository and service unit tests run as part of
the automated application test suite.

