# Integration Test Suite

## Overview

The integration test suite validates Smart Farm against
a real PostgreSQL database and running FastAPI application.

It complements the unit test suite by validating actual
infrastructure, HTTP communication and database persistence.

## Execution

Run the complete integration suite:

    make integration

The command starts the required Docker Compose services
and executes all integration validations sequentially.

Execution stops immediately if a validation fails.

## Integration Test Scripts

| Script | Responsibility |
|---|---|
| validate_database.py | Database constraints and integrity |
| validate_services.py | Repository and service integration |
| validate_cow_api.py | Cow REST API |
| validate_sensor_api.py | Sensor REST API |
| validate_measurement_api.py | Measurement ingestion |
| validate_persistence.py | Persistence across container recreation |
| validate_readiness.sh | Database unavailability and recovery |
| run_integration_tests.sh | Integration suite orchestration |

## Database Validation

The integration suite validates:

- Alembic migration revision.
- Database schema drift.
- Primary and foreign key constraints.
- Unique constraints.
- Measurement value constraints.
- Transaction rollback.
- Referential integrity.

## API Validation

The suite validates:

- Cow registration and retrieval.
- Sensor registration and retrieval.
- Measurement ingestion.
- Request validation.
- Domain exception handling.
- Idempotent registration.
- Conflicting record rejection.
- Concurrent measurement ingestion.
- Timestamp normalization.
- Out-of-order event handling.

## End-to-End Persistence

The persistence test validates the complete application
workflow across Docker container recreation.

The test performs the following operations:

1. Register a cow through the API.
2. Register weight and milk sensors.
3. Submit sensor measurements.
4. Retrieve and preserve the original API responses.
5. Remove Docker containers without removing volumes.
6. Recreate the application infrastructure.
7. Verify application readiness.
8. Retrieve previously registered entities.
9. Replay registrations and measurements.
10. Validate idempotency and unchanged responses.
11. Reject conflicting measurements.
12. Remove temporary test records.

The test confirms that identifiers, measurement values
and ingestion timestamps remain unchanged.

## Availability and Recovery

The readiness integration test temporarily stops PostgreSQL.

Expected behavior:

| Database state | Liveness | Readiness |
|---|---|---|
| Available | 200 | 200 |
| Unavailable | 200 | 503 |
| Recovered | 200 | 200 |

Application recovery does not require restarting the API.

## Test Data Isolation

Integration tests generate unique UUIDs for temporary records.

Temporary data is removed after test execution.

Database volumes are preserved during local persistence tests.

The PostgreSQL service remains inaccessible directly
from the host.

## Continuous Integration

GitHub Actions executes integration validations as
individual steps for improved failure visibility.

The integration job validates the complete application
against Docker Compose infrastructure.

UV is configured in the integration job to support
host-based persistence validation.

CI infrastructure and volumes are removed after execution.

## Safety Considerations

Integration tests temporarily interrupt and recreate
application containers.

Execute these tests only in development or isolated
CI environments.

Never execute this suite against production infrastructure.

## Quality Metrics

At the completion of Task 27:

- 196 passing unit tests.
- 100 percent application code coverage.
- 100 percent branch coverage.
- Database integration tests passed.
- HTTP integration tests passed.
- Concurrent ingestion tests passed.
- Persistence tests passed.
- Database recovery tests passed.
