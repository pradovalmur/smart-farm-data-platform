# Simulator Integration Tests

## Overview

The simulator integration suite validates the complete
ingestion workflow against the real Smart Farm REST API
and PostgreSQL infrastructure.

Tests execute the actual simulator CLI in subprocesses
without mocking the API or database.

## Architecture

The integration workflow consists of:

- Synthetic Parquet datasets.
- Standalone simulator CLI.
- Concurrent HTTP ingestion.
- FastAPI application.
- PostgreSQL persistence.
- JSON report validation.
- Database verification and cleanup.

## Test Data

Each test dataset contains:

- Two cows.
- Two sensors.
- Eight measurements.
- Four valid measurements.
- Four invalid measurements.

Synthetic reference entities use unique UUIDs to
isolate test records from existing application data.

The datasets are generated dynamically using PyArrow.

No original source datasets are required.

## Integration Scenarios

| Scenario | Expected result |
|---|---|
| Reference registration | Successful |
| Concurrent measurement ingestion | Successful |
| Positive weight and milk values | Accepted |
| Zero milk production | Accepted |
| Zero weight | Rejected |
| Negative measurements | Rejected |
| Null measurements | Rejected |
| Repeated ingestion | No duplicates |
| Reference conflict | Measurement ingestion blocked |
| Invalid CLI arguments | Exit code 2 |
| Invalid configuration | Exit code 2 |
| Missing dataset | Exit code 1 |
| API unavailable | Exit code 1 |
| Reference-only execution | Exit code 0 |
| JSON report generation | Successful |

## Database Validation

Integration tests independently verify:

- Reference entity persistence.
- Accepted measurement counts.
- Measurement values and units.
- Business validation rules.
- Natural key uniqueness.
- Idempotent ingestion.

## Test Isolation and Cleanup

Each execution creates unique synthetic entities.

Cleanup removes only measurements, sensors and cows
associated with the generated test identifiers.

Existing database records and persistent Docker
volumes are preserved.

Cleanup is performed through pytest fixture teardown.

## Local Execution

From the repository root:

    make simulator-integration

This command starts the required Docker Compose
infrastructure and executes the integration suite.

The infrastructure remains available after testing.

To execute integration tests directly:

    cd simulator
    uv run --locked pytest integration_tests/ --no-cov -v

## Quality Validation

    make simulator-check
    make simulator-coverage
    make simulator-integration
    make check

Unit tests and integration tests remain separate.

Unit coverage requires 100 percent statement and
branch coverage.

Integration tests do not contribute to the unit
coverage calculation because the simulator executes
in independent subprocesses.

## Continuous Integration

The integration suite is included in the existing
Infrastructure Integration GitHub Actions job.

The workflow:

1. Validates application and simulator quality.
2. Starts Docker Compose infrastructure.
3. Executes database and API validation.
4. Validates persistence and readiness recovery.
5. Installs isolated simulator dependencies.
6. Executes simulator integration tests.
7. Validates runtime security.
8. Uploads execution reports.
9. Removes ephemeral CI infrastructure.

JUnit results are exported to:

    reports/simulator-integration.xml

The report is included in the infrastructure-reports
GitHub Actions artifact.

## Security and Static Analysis

Ruff and Mypy validate the integration test directory.

The S101 exception is restricted to test files,
allowing standard pytest assertions.

Subprocess execution uses explicit argument lists
without shell execution.

## Local Validation Results

| Metric | Result |
|---|---:|
| Simulator unit tests | 393 passed |
| Smart Farm unit tests | 190 passed |
| Simulator integration tests | 10 passed |
| Total automated tests | 593 passed |
| Statement coverage | 100 percent |
| Branch coverage | 100 percent |
| Covered statements | 841 |
| Covered branches | 144 |
| Integration duration (seconds) | 7.62 |

## Existing Database Preservation

| Entity | Before tests | After tests |
|---|---:|---:|
| Cows | 128 | 128 |
| Sensors | 200 | 200 |
| Measurements | 976 | 976 |

All original record counts were preserved.

## Limitations

Integration tests require a running local Docker
environment and the expected Smart Farm Compose
configuration.

Synthetic datasets validate functionality but do
not represent full-scale ingestion performance.

## Next Steps

Task 51 will execute and validate the complete
original dataset containing 563627 measurements.
