# Smart Farm Sensor Simulator

Standalone Python application for simulating external
sensors and submitting cattle data through the Smart Farm API.

## Architecture

The simulator runs independently from Smart Farm.

It does not require Docker or direct database connectivity.

## Requirements

- Python 3.12
- UV
- Accessible Smart Farm HTTP API
- Local Parquet datasets

## Setup

    uv sync --locked

## Configuration

    cp .env.example .env

Default API endpoint:

    http://localhost:8000

Default dataset directory:

    ../cow_data

## Development

    uv run ruff check .
    uv run ruff format --check .
    uv run mypy src/ tests/
    uv run pytest

## Implementation Status

The standalone project and configuration are prepared.

Parquet reading, HTTP ingestion, concurrency management,
retry policies and ingestion reporting will be implemented
during the subsequent ingestion sprint.

## Parquet Dataset Reader

The simulator supports incremental reading of cows,
sensors and measurements Parquet datasets.

Configure the reading batch size using:

    BATCH_SIZE=1000

The reader preserves source records without applying
business validation rules.

See [Parquet Dataset Reader](../docs/parquet-dataset-reader.md).

## Payload Serialization

Source records are converted into typed JSON-compatible
payloads before HTTP submission.

The serialization layer normalizes UUIDs, birthdates
and Unix timestamps while preserving measurement values
for API-side validation.

See [Sensor Payload Serialization](../docs/sensor-payload-serialization.md).

## Asynchronous HTTP Client

The simulator uses HTTPX for asynchronous API communication,
connection pooling and configurable timeouts.

The HTTP client supports reference entity registration,
measurement ingestion and API health checks.

See [Asynchronous HTTP Client](../docs/asynchronous-http-client.md).

## Retry Policies and Error Handling

The simulator provides an asynchronous retry executor
with bounded retries, exponential backoff, full jitter
and Retry-After support.

HTTP responses and transport errors are classified
to distinguish temporary failures from permanent errors.

See [Retry Policies and Error Handling](../docs/retry-error-handling.md).

## Reference Entity Registration

The simulator registers cows and sensors before
measurement ingestion.

Reference registration integrates incremental Parquet
reading, typed payload serialization, asynchronous HTTP
communication and configurable retry policies.

Registration is idempotent and exposes structured
execution results.

See [Cow and Sensor Registration](../docs/reference-registration.md).

## Concurrent Measurement Ingestion

The simulator processes measurements using a bounded
producer-consumer architecture with asyncio.TaskGroup.

Configurable concurrency, backpressure, connection
pooling and retry policies support scalable ingestion
without loading the entire dataset into memory.

Business rejections are tracked separately from
operational failures.

See [Concurrent Measurement Ingestion](../docs/concurrent-measurement-ingestion.md).

## Ingestion Metrics and Reporting

The simulator provides structured execution metrics,
periodic progress reporting and consolidated reports.

Reports include execution duration, throughput,
accepted and rejected records, operational failures,
HTTP attempts and retry statistics.

Execution reports can be displayed in the terminal
or exported as structured JSON.

See [Ingestion Metrics and Reporting](../docs/ingestion-metrics-reporting.md).

## Command-Line Interface

Install the simulator dependencies:

    uv sync --locked

Display available CLI arguments:

    uv run --locked smart-farm-simulator --help

Run a controlled ingestion of 1000 measurements:

    uv run --locked smart-farm-simulator \
      --limit 1000 \
      --concurrency 20 \
      --progress-interval 200 \
      --report-dir ./reports

The CLI supports configuration overrides, API readiness
validation, execution metrics, progress reporting,
JSON export and standardized process exit codes.

Running without --limit processes the complete dataset.

See [Simulator CLI](../docs/simulator-cli.md).

## Integration Tests

The simulator includes end-to-end integration tests
against the real Smart Farm API and PostgreSQL.

Synthetic Parquet datasets are generated dynamically,
using isolated identifiers and automatic cleanup.

From the repository root:

    make simulator-check
    make simulator-coverage
    make simulator-integration

Integration tests are also executed automatically
by the GitHub Actions infrastructure integration job.

See [Simulator Integration Tests](../docs/simulator-integration-tests.md).

## Full Dataset Validation

The simulator successfully processed the complete
original dataset containing 563627 measurements.

Results:

- 551182 accepted measurements.
- 12445 expected business rejections.
- Zero operational failures.
- Zero duplicate measurements.
- Full-scale idempotency validated.
- Measurement throughput above 540 records/s.

See [Full Dataset Ingestion](../docs/full-dataset-ingestion.md).
