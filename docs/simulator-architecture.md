# Standalone Sensor Simulator

## Architecture Decision

The sensor simulator is implemented as an independent
Python application within the Smart Farm repository.

It represents an external data producer and communicates
with Smart Farm exclusively through its HTTP API.

## Project Isolation

The simulator has its own:

- Python package.
- Virtual environment.
- Dependency configuration.
- UV lockfile.
- Environment configuration.
- Unit tests.
- Code quality configuration.
- Continuous integration job.

The simulator does not depend on the Smart Farm Python package.

## Infrastructure

Docker Compose manages:

- PostgreSQL.
- Alembic migrations.
- FastAPI application.

The simulator runs outside Docker.

PostgreSQL is not exposed to the host, and the simulator
does not require database credentials.

## Dependency Management

The simulator uses:

- PyArrow for Parquet processing.
- HTTPX for HTTP communication.
- Pydantic Settings for configuration.

The Smart Farm application retains HTTPX as a development
dependency for API and integration testing.

Both projects have independent UV lockfiles.

## Configuration

| Variable | Default |
|---|---|
| API_BASE_URL | http://localhost:8000 |
| DATA_DIR | ../cow_data |
| INGESTION_CONCURRENCY | 20 |

Configuration paths are relative to the simulator directory.

## Development Commands

Execute from the repository root:

    make simulator-install
    make simulator-check
    make simulator-coverage

## Continuous Integration

The simulator has a dedicated CI job validating:

- Dependency lock integrity.
- Ruff linting and formatting.
- Mypy strict type checking.
- Dependency isolation.
- Unit tests.
- Code coverage.

Dependabot independently monitors simulator dependencies.

## Implementation Status

The standalone simulator foundation is complete.

Dataset processing, HTTP ingestion, bounded concurrency,
retry policies and ingestion metrics will be implemented
during the next sprint.

## Validation Results

- Smart Farm: 190 passing unit tests.
- Simulator: 6 passing unit tests.
- Both projects: 100 percent code coverage.
- Infrastructure integration suite passed.
- End-to-end persistence validation passed.
