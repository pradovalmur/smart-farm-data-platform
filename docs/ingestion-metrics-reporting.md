# Ingestion Metrics and Reporting

## Overview

The simulator provides structured execution metrics,
periodic progress reporting and consolidated reports
for reference registration and measurement ingestion.

No additional external dependencies are required.

## Components

- reporting/metrics.py: Immutable metric and report models.
- reporting/progress.py: Periodic progress reporting.
- reporting/reporter.py: Terminal formatting and JSON export.
- reporting/execution.py: Monitored ingestion orchestration.

## Execution Metrics

Each execution exposes:

- Unique execution identifier.
- UTC start and finish timestamps.
- Total execution duration.
- Expected and processed record counts.
- Created and existing records.
- Accepted and rejected records.
- Operational failures.
- HTTP attempts and retries.
- Acceptance, rejection and failure rates.
- Completion rate.
- Throughput in records per second.
- Overall execution status.

## Timing

Execution timestamps use timezone-aware UTC datetime values.

Elapsed durations use perf_counter to avoid clock
adjustment issues.

Metrics are calculated independently for each dataset
and consolidated into an execution report.

## Progress Reporting

ProgressReporter logs completed records at configurable
intervals.

The default interval is 10000 records.

Progress includes:

- Processed and expected records.
- Completion percentage.
- Elapsed duration.
- Current cumulative throughput.

The measurement ingestion service exposes an optional
callback invoked after each completed record.

Progress includes successful, rejected and failed records.

## Execution Orchestration

The reported ingestion workflow:

1. Generates a unique execution identifier.
2. Reads expected dataset counts from Parquet metadata.
3. Registers cows.
4. Registers sensors.
5. Validates reference registration completeness.
6. Executes concurrent measurement ingestion.
7. Produces consolidated execution metrics.

Measurement ingestion is skipped when reference
registration fails or is incomplete.

## Success Criteria

Reference registration requires all expected records
to be successfully registered.

Measurement ingestion permits business rejections
but requires all expected records to be accounted for
without operational failures.

## Report Formats

The simulator supports:

- Human-readable terminal reports.
- Structured JSON reports.

JSON reports contain execution metadata, consolidated
metrics and individual dataset metrics.

JSON serialization rejects non-finite numeric values.

## Real Infrastructure Validation

Validation was performed against the Docker Compose
environment with a limit of 1000 measurements.

| Metric | Cows | Sensors | Measurements |
|---|---:|---:|---:|
| Expected | 128 | 200 | 1000 |
| Processed | 128 | 200 | 1000 |
| Existing | 128 | 200 | 976 |
| Created | 0 | 0 | 0 |
| Rejected | 0 | 0 | 24 |
| Operational failures | 0 | 0 | 0 |
| Completion rate | 100% | 100% | 100% |
| Duration (seconds) | 0.318 | 0.539 | 1.834 |
| Throughput (records/s) | 401.96 | 371.36 | 545.14 |

## Consolidated Execution Results

| Metric | Result |
|---|---:|
| Total processed | 1328 |
| Total accepted | 1304 |
| Total rejected | 24 |
| Operational failures | 0 |
| HTTP attempts | 1328 |
| Retries | 0 |
| Duration (seconds) | 2.702 |
| Throughput (records/s) | 491.45 |
| Status | Completed |

Progress reporting was validated at intervals of
200 measurements.

JSON export was validated against the original
structured report.

## Automated Validation

- 22 metric tests.
- 6 progress reporting tests.
- 5 report formatting and export tests.
- 14 monitored execution tests.
- 1 measurement progress callback test.
- 48 new automated tests.
- 342 total simulator tests.
- 190 Smart Farm tests.
- 532 total automated tests.
- 100 percent simulator statement coverage.
- 100 percent simulator branch coverage.
- Ruff and Mypy passed.

## Limitations

Fatal exceptions propagate to the caller and may
interrupt execution before report generation.

CLI error handling and process exit codes will be
implemented in Task 49.

Full dataset ingestion and performance validation
remain within the scope of Task 51.

## Next Steps

Task 49 will expose the ingestion workflow through
a standalone command-line interface.
