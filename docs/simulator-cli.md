# Simulator Command-Line Interface

## Overview

The Smart Farm simulator provides a standalone command-line
interface for reference registration and concurrent
sensor measurement ingestion.

The CLI uses Python argparse without introducing
additional external dependencies.

## Installation

From the simulator directory:

    uv sync --locked

## Entrypoints

The simulator supports two equivalent entrypoints:

    uv run --locked smart-farm-simulator --help

    uv run --locked python -m smart_farm_simulator --help

## Command-Line Arguments

| Argument | Description | Default |
|---|---|---|
| --api-base-url | Smart Farm API URL | Simulator settings |
| --data-dir | Parquet dataset directory | Simulator settings |
| --concurrency | Concurrent measurement workers | 20 |
| --batch-size | Parquet reader batch size | 1000 |
| --limit | Maximum measurements to process | Unlimited |
| --progress-interval | Progress reporting interval | 10000 |
| --report-dir | JSON report output directory | Disabled |
| --log-level | Application logging level | INFO |

## Configuration Precedence

Simulator settings are resolved in the following order:

1. Explicit CLI arguments.
2. Environment variables.
3. Local .env file.
4. Default application settings.

CLI-specific options such as limit, progress interval,
report directory and logging level are managed by argparse.

## Execution Workflow

1. Parse command-line arguments.
2. Validate simulator configuration.
3. Configure application logging.
4. Initialize dataset reader and retry executor.
5. Initialize asynchronous HTTP client.
6. Verify API readiness.
7. Register reference entities.
8. Execute concurrent measurement ingestion.
9. Generate consolidated execution report.
10. Optionally export a JSON report.
11. Return the appropriate process exit code.

HTTP client resources are automatically released.

## Controlled Ingestion

Process a sample of 1000 measurements:

    uv run --locked smart-farm-simulator \
      --limit 1000 \
      --concurrency 20 \
      --progress-interval 200 \
      --report-dir ./reports

Register reference entities without submitting measurements:

    uv run --locked smart-farm-simulator --limit 0

The source datasets must remain available, including
the measurement dataset required for metadata validation.

## Full Dataset Ingestion

Running without a measurement limit processes the
complete source dataset.

    uv run --locked smart-farm-simulator \
      --concurrency 20 \
      --progress-interval 10000 \
      --report-dir ./reports

Full dataset validation is reserved for Task 51.

## Exit Codes

| Code | Description |
|---|---|
| 0 | Successful execution |
| 1 | Operational or execution failure |
| 2 | Invalid arguments or configuration |
| 130 | User interruption |

Expected business rejections do not cause execution failure.

## Error Handling

The CLI handles:

- Invalid command-line arguments.
- Invalid simulator configuration.
- Settings loading errors.
- API communication failures.
- Unexpected HTTP responses.
- Dataset reading failures.
- Filesystem errors.
- Unexpected execution errors.
- Keyboard interruptions.

Known operational errors produce concise error messages.

Detailed tracebacks are available through DEBUG logging.

Unexpected exceptions retain their full traceback.

## Real Infrastructure Validation

The CLI was validated against the Docker Compose
environment using a sample of 1000 measurements.

| Metric | Result |
|---|---:|
| Cows processed | 128 |
| Sensors processed | 200 |
| Measurements processed | 1000 |
| Existing measurements | 976 |
| Created measurements | 0 |
| Rejected measurements | 24 |
| Total processed | 1328 |
| Total accepted | 1304 |
| Operational failures | 0 |
| Retries | 0 |
| Measurement throughput (records/s) | 546.56 |
| Total duration (seconds) | 2.561 |
| Exit code | 0 |

JSON report contents were independently validated.

## Failure Scenario Validation

| Scenario | Expected exit code |
|---|---:|
| Invalid concurrency | 2 |
| Negative measurement limit | 2 |
| Concurrency above configured maximum | 2 |
| API unavailable | 1 |
| Dataset unavailable | 1 |
| Zero measurement limit | 0 |

All scenarios returned the expected exit codes.

## Automated Validation

- 41 CLI argument, configuration and error handling tests.
- 5 CLI execution tests.
- 5 module entrypoint tests.
- 51 new automated tests.
- 393 total simulator tests.
- 190 Smart Farm tests.
- 583 total automated tests.
- 100 percent simulator statement coverage.
- 100 percent simulator branch coverage.
- Ruff and Mypy passed.

Temporary test paths use isolated pytest fixtures
without disabling Ruff security rules.

## Known Limitations

Fatal exceptions may interrupt execution before a
consolidated JSON report can be generated.

Exceptions grouped by asyncio.TaskGroup may retain
full tracebacks.

An unlimited execution processes the entire dataset.

## Next Steps

Task 50 will introduce automated simulator integration
tests against the real Smart Farm infrastructure.

Task 51 will execute and validate the complete dataset.
