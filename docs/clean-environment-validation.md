# Clean Environment Validation

## Objective

Validate that an independent evaluator can clone,
install, deploy and execute the Smart Farm platform
without relying on an existing development environment.

## Environment

- Validation date: 2026-11-27
- macOS ARM64
- Python 3.12.12
- Independent Git repository clone
- Independent Python virtual environments
- Docker Compose project: smart-farm-validation
- API port: 8001
- Independent PostgreSQL persistent volume

## Installation Results

- Repository clone: passed
- Locked dependency installation: passed
- Application unit tests: 389 passed
- Application Python coverage: 100%
- Simulator unit tests: 393 passed
- Ruff linting and formatting: passed
- Mypy static type checking: passed
- Docker image builds: passed
- Database initialization: passed
- Liveness and readiness checks: passed

## Ingestion Validation

A limited ingestion of the original dataset was
performed using ten concurrent workers.

| Metric | Result |
|---|---:|
| Registered cows | 128 |
| Registered sensors | 200 |
| Processed measurements | 1000 |
| Accepted measurements | 976 |
| Rejected measurements | 24 |
| Operational failures | 0 |
| Retries | 0 |
| Total HTTP requests | 1328 |
| Total duration (seconds) | 2.316 |
| Measurement throughput (records/s) | 635.87 |

Rejected measurements were handled according to
the application validation rules.

## Reporting Validation

- PostgreSQL analytical queries: passed
- Historical reporting: passed
- Reporting date boundaries: passed
- Health indicators: passed
- Missing data handling: passed
- Concurrent write snapshot consistency: passed
- REST API reporting: passed
- Dashboard rendering: passed
- JSON, CSV and text exports: passed
- Synthetic test data cleanup: passed

The dashboard successfully displayed ingested data
for the historical reporting date 2020-08-23.

## Persistence

All application containers were removed and
recreated without deleting the PostgreSQL volume.

The application recovered successfully and
previously ingested data remained available.

## Isolation

The validation environment used a separate Compose
project, network, database volume and API port.

The original development dataset was not used
as the validation database.

## Limitations

The clean environment validation processed a
representative subset of 1000 measurements.

Full dataset ingestion and idempotent replay
were validated separately during Sprint 2.

## Conclusion

The application was successfully installed,
deployed and executed from a clean repository clone.

The validation demonstrated reproducibility,
functional correctness and persistent data storage.
