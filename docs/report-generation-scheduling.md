# Report Generation and Scheduling

## Overview

The Smart Farm reporting CLI provides manual and scheduled
daily report generation independently of the REST API
and web dashboard.

It reuses the consolidated reporting service and
read-only repeatable read database transactions.

## Components

- reporting/cli.py
- reporting/exporter.py
- scripts/generate_daily_report.sh
- Makefile
- pyproject.toml

## Command-Line Interface

Available arguments:

| Argument | Description | Default |
|---|---|---|
| --date | Reporting date in YYYY-MM-DD format | Previous UTC day |
| --format | json, csv or text | text |
| --output-dir | Report destination directory | stdout |
| --log-level | Logging verbosity | INFO |

### Manual Execution

    docker compose exec -T api smart-farm-report \
      --date 2024-07-10 --format text

### Independent Container Execution

    docker compose run --rm --no-deps -T api \
      smart-farm-report --date 2024-07-10 --format json

The reporting process does not require the REST API
to be running, but requires PostgreSQL availability
and an initialized database schema.

## Export Formats

### JSON

Complete analytical report using the REST API
response contract.

Preserves analytical precision, individual indicators,
herd summary and null values.

### CSV

Flat representation with one record per eligible cow.

Missing values are represented by empty fields.

Potential spreadsheet formulas in cow names are escaped.

### Text

Human-readable herd summary and individual cow reports.

Numerical metrics are displayed with two decimal places.

Missing values are represented as N/A.

## File Publication

The Python exporter supports atomic file replacement
using temporary files within the destination filesystem.

The scheduling wrapper provides:

- Strict reporting date validation.
- Independent one-shot Docker execution.
- Exclusive directory-based locking.
- Temporary report generation.
- JSON population and date validation.
- Atomic publication.
- Cleanup on success and handled failures.
- Restricted file permissions.

Repeated executions replace the report for the same
date and format rather than creating duplicate files.

A failed scheduled execution preserves the previously
published report.

## Exit Codes

| Code | Description |
|---|---|
| 0 | Successful report generation |
| 1 | Operational failure |
| 2 | Invalid arguments or configuration |
| 130 | Interrupted execution |
| 143 | Scheduling wrapper terminated by SIGTERM |

Application logs are written to stderr, keeping
stdout suitable for structured report output.

## Makefile Commands

Generate a historical report:

    make report DATE=2024-07-10

Generate the previous UTC day's report:

    make report

Display CLI help:

    make report-help

Override the output directory:

    REPORT_DIR=/path/to/reports make report DATE=2024-07-10

The default destination is:

    $HOME/projects/smart-farm-generated-reports

Generated reports are stored outside the repository.

## Scheduling Strategy

Recommended daily schedule: 02:00 UTC.

Cron expression:

    0 2 * * *

The scheduler executes the reporting wrapper without
a date argument, generating the previous UTC day's report.

### Cron Example

On a host whose cron scheduler uses UTC:

    0 2 * * * /bin/bash /path/to/smart-farm-data-platform/scripts/generate_daily_report.sh >> /path/to/reporting.log 2>&1

The host must provide:

- Docker Engine and Docker Compose.
- Python 3.12 or another compatible Python version.
- Access to the deployed Compose project.
- A writable persistent output directory.
- Appropriate PATH configuration.
- PostgreSQL availability.

Cron timezone configuration must be verified
before activating the schedule.

### Kubernetes Production Strategy

For future Kubernetes deployment, use a CronJob with:

- Schedule: 0 2 * * *
- Timezone: Etc/UTC
- Concurrency policy: Forbid
- Restart policy: Never
- Bounded retries and execution deadline
- Persistent volume for generated reports
- Database credentials supplied through Secrets
- Non-root execution
- Read-only container root filesystem

The existing API image can execute smart-farm-report
directly without running the HTTP server.

The persistent output volume must be writable by
the reporting container user.

Kubernetes deployment is a proposed production
strategy and has not been deployed or validated.

## Historical Dataset Validation

Reference date: 2024-07-10.

| Metric | Result |
|---|---:|
| Eligible cows | 128 |
| Cows with milk data | 126 |
| Cows with weight data | 128 |
| Milk production (L) | 1893.78 |
| Milk measurements | 399 |
| Average latest weight (kg) | 547.54 |
| Health alerts | 3 |
| No health alerts | 123 |
| Insufficient health data | 2 |
| Data quality warnings | 36 |

### Generated Files

| Format | Records | Approximate size |
|---|---:|---:|
| JSON | 128 | 180 KiB |
| CSV | 128 | 30 KiB |
| Text | 128 | 34 KiB |

All three formats were successfully generated
using independent Docker containers.

## Operational Validation

The following scenarios were successfully validated:

- Manual CLI report generation.
- Independent Docker container execution.
- JSON, CSV and text exports.
- Makefile report generation.
- Scheduled reporting wrapper execution.
- Repeated report generation without duplicate files.
- Concurrent execution lock rejection.
- Invalid reporting date rejection.
- Restricted output file permissions.
- PostgreSQL failure handling.
- Operational failure exit code.
- Previous report preservation verified by SHA-256.
- Temporary file and lock cleanup.
- PostgreSQL and reporting recovery.

## Automated Tests

Forty-three additional unit tests were implemented.

| Metric | Result |
|---|---:|
| Application unit tests | 385 |
| Reporting CLI tests | 21 |
| Reporting exporter tests | 22 |
| Covered Python statements | 903 |
| Covered Python branches | 64 |
| Python statement coverage | 100% |
| Python branch coverage | 100% |

Ruff formatting, linting and Mypy passed.

Shell wrapper operational behavior was validated
separately in the local Docker environment.

## Limitations

- Daily scheduling has not been activated.
- Kubernetes deployment remains a production proposal.
- Abrupt termination with SIGKILL may leave a stale lock.
- Stale locks require verification before manual removal.
- Locking is local to the configured output directory.
- Atomic replacement does not provide report version history.
- Late-arriving measurements may require historical regeneration.
- Production monitoring, alerting and retention policies
  must be configured according to operational requirements.

## Conclusion

Manual and scheduler-compatible daily reporting
has been implemented and validated.

The solution supports three export formats,
safe publication, concurrency protection and
recovery from database failures.

No additional third-party dependencies, database
migrations or permanent services were required.
