# Smart Farm Data Platform

![CI](https://github.com/pradovalmur/smart-farm-data-platform/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/Python-3.12-blue)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-blue)
![Coverage](https://img.shields.io/badge/Python%20coverage-100%25-brightgreen)

A containerized data engineering platform for collecting,
validating, storing and analyzing cattle sensor measurements.

Developed for the NNDAP Data Engineering Assignment.

## Features

- REST API for cow, sensor and measurement registration.
- Persistent PostgreSQL storage.
- Runtime type validation with Pydantic.
- Standalone asynchronous Parquet ingestion simulator.
- Idempotent ingestion and configurable retry policies.
- Daily milk production per cow.
- Latest valid cattle weight.
- Rolling 30-day average weight.
- Configurable health and data quality indicators.
- Historical reporting.
- Responsive web dashboard.
- JSON, CSV and text report exports.
- Scheduler-compatible daily report generation.
- Automated testing and container security scanning.

## Architecture

```mermaid
flowchart TD
    A[Parquet Datasets] --> B[Standalone Sensor Simulator]
    B -->|Individual HTTP requests| C[FastAPI]
    C --> D[Pydantic Validation]
    D --> E[Application Services]
    E --> F[Repositories]
    F --> G[(PostgreSQL)]
    H[Alembic Migrations] --> G
    G --> I[Reporting Repository]
    I --> J[Reporting Service]
    J --> K[Reporting API]
    J --> L[Web Dashboard]
    J --> M[Reporting CLI]
    N[External Scheduler - Optional] --> M
    M --> O[JSON / CSV / Text]
```

The simulator runs independently and communicates with
the platform exclusively through the REST API.

Analytical aggregation is executed directly in PostgreSQL.
All reporting interfaces reuse the same reporting service.

## Technology Stack

| Component | Technology |
|---|---|
| Language | Python 3.12 |
| REST API | FastAPI |
| Validation | Pydantic |
| Database | PostgreSQL 16 |
| Database access | SQLAlchemy and Psycopg |
| Migrations | Alembic |
| Dataset processing | PyArrow |
| HTTP ingestion | HTTPX and asyncio |
| Dashboard | Jinja2, CSS and JavaScript |
| Packaging | UV |
| Infrastructure | Docker Compose |
| Testing | Pytest |
| Code quality | Ruff and Mypy |
| CI/CD | GitHub Actions |
| Security scanning | Trivy |

## Quick Start

### Prerequisites

- Git.
- Docker Engine or Docker Desktop.
- Docker Compose v2.
- UV.
- Python 3.12.
- Make and Bash.
- Original assignment Parquet datasets for historical ingestion.

### 1. Configure the environment

```bash
cp .env.example .env
```

The provided credentials are intended for local
assignment evaluation only.

### 2. Start the platform

```bash
docker compose up -d --build --wait --wait-timeout 120
```

Docker Compose starts PostgreSQL, applies database
migrations and starts the REST API.

### 3. Access the application

| Interface | URL |
|---|---|
| OpenAPI documentation | http://localhost:8000/docs |
| Dashboard | http://localhost:8000/dashboard |
| Liveness | http://localhost:8000/health/live |
| Readiness | http://localhost:8000/health/ready |

### 4. Prepare the datasets

Place the original assignment datasets in:

```text
cow_data/
├── cows.parquet
├── sensors.parquet
└── measurements.parquet
```

The original assignment document and datasets are
intentionally excluded from version control.

### 5. Install the simulator

```bash
make simulator-install
```

### 6. Run ingestion

From the repository root:

```bash
(
  cd simulator
  uv run --locked smart-farm-simulator \
    --api-base-url http://localhost:8000 \
    --data-dir ../cow_data \
    --concurrency 20 \
    --batch-size 1000 \
    --progress-interval 10000
)
```

The simulator registers cows and sensors before
submitting individual measurement records.

Running without --limit processes the full dataset.

For a quick validation, add --limit 1000.

Repeated execution is idempotent.

## REST API

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /cows/{id} | Register a cow |
| GET | /cows/{id} | Cow details and latest measurement |
| POST | /sensors/{id} | Register a sensor |
| GET | /sensors/{id} | Retrieve sensor details |
| POST | /measurements | Submit a measurement |
| GET | /reports/daily?date=2024-07-10 | Daily analytical report |
| GET | /dashboard | Reporting dashboard |
| GET | /health/live | Liveness |
| GET | /health/ready | Readiness |

Interactive request schemas and examples are available
through the OpenAPI interface.

## Reporting

### Web Dashboard

After completing the historical dataset ingestion,
open:

http://localhost:8000/dashboard\?date\=2024-07-10

The dashboard displays herd summaries, individual cow
metrics, health alerts and measurement coverage warnings.

### REST API

```bash
curl -fsS \
  'http://localhost:8000/reports/daily?date=2024-07-10'
```

### Standalone Reporting CLI

```bash
docker compose run --rm --no-deps -T api \
  smart-farm-report \
  --date 2024-07-10 \
  --format text
```

Supported formats: json, csv and text.

When no date is provided, the previous UTC day is used.

### Scheduled Report Wrapper

```bash
make report DATE=2024-07-10
```

Generate the previous day's report:

```bash
make report
```

Reports are published atomically to the configured
output directory.

Override the default location:

```bash
REPORT_DIR="$HOME/smart-farm-reports" \
  make report DATE=2024-07-10
```

The wrapper can be invoked by an external scheduler.
Automatic daily scheduling is not enabled by default.

## Data Validation and Assumptions

- Null and negative measurements are rejected.
- Zero milk production is valid.
- Zero cattle weight is invalid.
- Missing observations are not imputed.
- Milk measurements represent individual production quantities.
- Reporting intervals use UTC and measurement event time.
- Latest weight is evaluated as of the selected reporting date.
- Rolling weight averages include the selected date and
  the preceding 29 calendar days.
- Health indicators are configurable analytical heuristics,
  not veterinary diagnoses.
- Measurement coverage warnings are separate from health alerts.

See [Data Validation](docs/data-validation.md) and
[Reporting Architecture](docs/reporting-architecture.md).

## Full Dataset Validation

| Metric | Result |
|---|---:|
| Registered cows | 128 |
| Registered sensors | 200 |
| Total source measurements | 563627 |
| Accepted measurements | 551182 |
| Rejected measurements | 12445 |
| Operational failures | 0 |
| Duplicate measurements after replay | 0 |
| Initial measurement throughput | 557.17 records/s |

All source records were individually submitted to the API.

See [Full Dataset Ingestion](docs/full-dataset-ingestion.md).

## Example Daily Report

Historical reporting date: 2024-07-10.

| Metric | Result |
|---|---:|
| Eligible cows | 128 |
| Cows with milk data | 126 |
| Total recorded milk production | 1893.78 L |
| Milk measurements | 399 |
| Average latest weight | 547.54 kg |
| Potential health alerts | 3 |
| No health alerts | 123 |
| Insufficient health data | 2 |
| Data quality warnings | 36 |

## Testing

Install development dependencies:

```bash
make install
make simulator-install
```

Run application tests:

```bash
make check
make coverage
```

Run simulator tests:

```bash
make simulator-check
make simulator-coverage
```

Run integration suites:

```bash
make integration
make simulator-integration
make reporting-integration
```

### Validation Results

| Metric | Result |
|---|---:|
| Application unit tests | 389 |
| Simulator unit tests | 393 |
| Simulator integration tests | 10 |
| Application Python coverage | 100% |
| Simulator Python coverage | 100% |

Additional integration scripts validate database
constraints, API contracts, persistence, reporting
and concurrent transaction consistency.

The project was also successfully validated from
an independent clean repository clone.

## Performance

Run a reporting benchmark:

```bash
make reporting-benchmark \
  REPORT_DATE=2024-07-10 \
  REPORT_ITERATIONS=30
```

Observed local results with the complete historical dataset:

| Metric | Result |
|---|---:|
| Analytical queries per report | 5 |
| Observed SQL commands | 6 |
| Median generation latency | 10.470 ms |
| P95 generation latency | 11.120 ms |
| Median JSON serialization | 0.272 ms |

These are local sequential benchmarks, not production
performance guarantees.

## Persistence

PostgreSQL stores data in a named Docker volume.

Stop the platform while preserving persisted data:

```bash
docker compose down
```

Restart:

```bash
docker compose up -d --wait
```

WARNING: docker compose down -v removes the database
volume and permanently deletes its persisted contents.

## Security

The application uses:

- Multi-stage Docker builds.
- Isolated runtime dependencies.
- Non-root API and migration containers.
- Read-only application filesystems.
- Dropped Linux capabilities.
- No-new-privileges.
- Localhost-only API exposure.
- Internal PostgreSQL networking.
- Automated vulnerability scanning.
- CycloneDX SBOM generation.

The local deployment is not intended for direct
public internet exposure.

Production authentication, tenant isolation,
TLS termination and managed secrets are required
before external deployment.

See [Final Security Review](docs/final-security-review.md) for vulnerability findings and residual risks.

## Production Architecture

The current implementation is intentionally
optimized for the assignment workload.

The proposed European-scale architecture introduces
tenant-aware ingestion, Kubernetes, durable event streams,
regional database scaling and historical object storage.

See [Production Architecture](docs/production-architecture.md).

## Repository Structure

```text
smart-farm-data-platform/
├── .github/       CI workflows and dependency updates
├── docs/          Technical documentation
├── migrations/    Alembic migrations
├── scripts/       Integration tests and reporting tools
├── simulator/     Independent sensor simulator
├── src/           Application source code
├── tests/         Application unit tests
├── Dockerfile
├── docker-compose.yml
├── Makefile
├── pyproject.toml
└── uv.lock
```

## Documentation

| Document | Description |
|---|---|
| [Assignment Compliance](docs/assignment-requirements.md) | Requirements traceability |
| [Clean Environment Validation](docs/clean-environment-validation.md) | Reproducible deployment |
| [Data Model](docs/data-model.md) | PostgreSQL schema |
| [Simulator](simulator/README.md) | Ingestion configuration |
| [Full Dataset Ingestion](docs/full-dataset-ingestion.md) | Ingestion results |
| [Reporting Architecture](docs/reporting-architecture.md) | Analytical business rules |
| [Reporting API](docs/reporting-api.md) | API contract |
| [Dashboard](docs/reporting-dashboard.md) | Reporting interface |
| [Report Scheduling](docs/report-generation-scheduling.md) | CLI and scheduling |
| [Performance](docs/reporting-integration-performance.md) | Benchmarks |
| [Container Security](docs/container-security.md) | Container hardening |
| [Production Architecture](docs/production-architecture.md) | Future scalability |
| [Continuous Integration](docs/continuous-integration.md) | CI pipeline |

## Project Status

Assignment functionality implemented and validated.

The production architecture is a documented proposal.
European-scale deployment and load testing remain
future work.
