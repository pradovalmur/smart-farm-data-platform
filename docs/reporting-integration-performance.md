# Reporting Integration and Performance

## Overview

The reporting integration suite validates analytical
processing against a real PostgreSQL database.

It also validates consistency across the REST API,
web dashboard and standalone reporting CLI.

## Components

- scripts/validate_reporting_database.py
- scripts/validate_reporting_interfaces.py
- scripts/benchmark_reporting.py
- scripts/run_integration_tests.sh
- .github/workflows/ci.yml

## Integration Testing

Run reporting integration tests:

    make reporting-integration

Synthetic records use unique UUIDs and are removed
after execution.

Existing historical measurements are preserved.

### Database Validation

The following scenarios were successfully validated:

- Eligible cow population.
- Historical birthdate filtering.
- Daily reporting boundaries.
- Rolling 30-day reporting boundaries.
- Latest valid weight.
- Valid zero milk production.
- Missing analytical values.
- Weight loss indicators.
- Milk production indicators.
- Measurement coverage warnings.
- Constant analytical query count.
- Repeatable read transaction isolation.
- Read-only reporting transactions.
- Snapshot consistency during concurrent writes.
- Visibility of committed data in subsequent transactions.

### Interface Validation

The following interfaces were successfully validated:

- REST API reporting contract.
- Dashboard population and alert consistency.
- Dashboard static asset delivery.
- CLI JSON consistency with the REST API.
- CSV export consistency.
- Human-readable text export.
- Invalid reporting dates.
- Historical reporting.

An additional dashboard date validation correction
ensures strict YYYY-MM-DD formatting.

Four unit tests were added for invalid date formats.

## Performance Benchmark

Run the benchmark:

    make reporting-benchmark \
      REPORT_DATE=2024-07-10 \
      REPORT_ITERATIONS=30

The benchmark uses:

- Three warm-up executions.
- Thirty measured executions per reporting date.
- Monotonic high-resolution timing.
- SQLAlchemy SQL execution event instrumentation.
- Separate JSON serialization timing.
- Separate Python memory allocation measurement.
- Nearest-rank P95 calculation.

The benchmark does not modify persisted records.

## Environment

- Local macOS environment.
- ARM64 architecture.
- Docker Compose.
- PostgreSQL 16.
- Python 3.12.
- Historical Smart Farm sensor dataset.

## Benchmark Results

| Metric | 2020-07-10 | 2022-07-10 | 2024-07-10 |
|---|---:|---:|---:|
| Eligible cows | 60 | 128 | 128 |
| Cows with milk data | 0 | 60 | 126 |
| Cows with weight data | 0 | 60 | 128 |
| Minimum generation (ms) | 2.939 | 6.996 | 10.189 |
| Median generation (ms) | 3.074 | 7.283 | 10.470 |
| P95 generation (ms) | 3.575 | 7.843 | 11.120 |
| Maximum generation (ms) | 3.586 | 16.866 | 19.745 |
| Median serialization (ms) | 0.111 | 0.268 | 0.272 |
| Peak Python allocations (KiB) | 452.88 | 991.61 | 1020.49 |
| JSON payload (bytes) | 57222 | 127412 | 133309 |
| Analytical queries | 5 | 5 | 5 |
| Observed SQL commands | 6 | 6 | 6 |

An independent repetition of the 2024 benchmark
produced a median of 10.559 ms and P95 of 12.252 ms.

## Query Efficiency

Every consolidated report uses five analytical queries:

1. Eligible cows.
2. Daily milk production.
3. Latest cow weight.
4. Rolling 30-day average weight.
5. Historical milk production baseline.

One additional SQL command configures the reporting
transaction.

The observed SQL command count remained constant
across all benchmark scenarios.

No application-level N+1 query behavior was observed.

This does not imply constant database execution cost,
as query processing depends on the volume and
distribution of historical measurements.

## Transaction Consistency

Reporting uses PostgreSQL REPEATABLE READ
and READ ONLY transactions.

An integration test committed a new milk measurement
using an independent database session.

The existing reporting transaction continued to
return the original report.

A subsequent reporting transaction correctly included
the newly committed measurement.

This validates snapshot consistency during
concurrent database writes.

## Quality Results

| Metric | Result |
|---|---:|
| Application unit tests | 389 |
| Covered Python statements | 906 |
| Covered Python branches | 66 |
| Python statement coverage | 100% |
| Python branch coverage | 100% |
| Mypy checked files | 91 |
| Ruff formatted files | 124 |

Ruff, Mypy and Actionlint passed.

## CI Integration

Reporting integration tests are included in the
existing infrastructure integration workflow.

Tests use synthetic records and do not require
the original historical dataset.

Application unit tests now enforce 100% statement
and branch coverage.

Performance benchmarks remain independently
executable to avoid unstable latency-based
CI failures.

## Limitations

- Benchmarks represent local sequential executions.
- Results are not production latency guarantees.
- Timings exclude HTTP transport and browser rendering.
- Peak Python allocations are not total process RSS.
- PostgreSQL memory consumption is not included.
- Concurrent database writes were validated for
  consistency, not sustained throughput.
- Full European-scale load testing has not been performed.
- Large deployments require additional workload,
  capacity and query-plan validation.

## Conclusion

The reporting implementation demonstrated consistent
analytical results across all supported interfaces.

All measured reporting scenarios maintained a
constant SQL command count.

The most complete historical scenario produced
a median report generation time of 10.470 ms
and P95 of 11.120 ms in the local environment.
