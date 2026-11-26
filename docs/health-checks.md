# Application Health Checks

## Overview

Smart Farm provides independent liveness and readiness
endpoints for application health monitoring.

## Liveness Endpoint

GET /health/live

Verifies that the application is running.

Response: HTTP 200

    {"status": "healthy"}

This endpoint does not depend on database connectivity.

## Readiness Endpoint

GET /health/ready

Verifies that the application can communicate with
PostgreSQL by executing a SELECT 1 statement.

Successful response: HTTP 200

    {
      "status": "ready",
      "database": "available"
    }

Unavailable database response: HTTP 503

    {
      "status": "not_ready",
      "database": "unavailable"
    }

Internal database errors and connection details are
not exposed in HTTP responses.

## Database Recovery

SQLAlchemy connection pooling uses pool_pre_ping
to detect invalid database connections.

When PostgreSQL becomes available again, the application
can recover connectivity without restarting the API.

## Docker Compose

The API container healthcheck uses the readiness endpoint.

The container is considered healthy when the application
can successfully communicate with PostgreSQL.

An unhealthy container is not automatically restarted
solely because its healthcheck fails.

## Future Kubernetes Deployment

Recommended probe configuration:

- livenessProbe: GET /health/live
- readinessProbe: GET /health/ready

Database unavailability should affect application
readiness without triggering unnecessary API restarts.

## Testing

The implementation adds six unit tests covering:

- Successful database connectivity.
- Database operational errors.
- Generic SQLAlchemy errors.
- Liveness independence.
- Database connectivity recovery.
- Internal error information protection.

Automated integration validation:

    bash scripts/validate_readiness.sh

The integration script temporarily stops PostgreSQL,
validates both endpoints and restores the database.

It must only be executed in development and test
environments.

## Continuous Integration

The infrastructure integration job validates:

- Healthy application readiness.
- PostgreSQL unavailability.
- Liveness during database failure.
- Automatic database connectivity recovery.

## Quality Metrics

At the completion of Task 26:

- 196 passing unit tests.
- 100 percent application code coverage.
- 100 percent branch coverage.
- Zero test warnings.
- Automated readiness integration validation passed.
