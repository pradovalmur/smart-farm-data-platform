# Latest Cow Weight Retrieval

## Overview

The reporting repository retrieves the latest valid
weight measurement for each eligible cow relative
to a selected historical reporting date.

## Implementation

Components:

- reporting/periods.py
- reporting/results.py
- repositories/reporting.py

The repository returns immutable LatestCowWeight
results containing:

- Cow identifier.
- Latest valid weight in kilograms.
- Latest weight measurement timestamp.

## Business Rules

- Only sensors with unit kg are included.
- Weight measurements must be strictly positive.
- Reporting date boundaries use UTC.
- Measurements must precede the exclusive end
  of the selected reporting date.
- Measurements from previous days are allowed.
- Cows born after the reporting date are excluded.
- Missing weight and timestamp values are null.
- Results are ordered by cow identifier.

Deterministic measurement ordering:

    measured_at DESC, id DESC

## Query Architecture

The query uses LEFT JOIN LATERAL to retrieve
the latest valid weight for each eligible cow.

The lateral subquery applies the sensor unit,
positive weight and historical cutoff filters.

LIMIT 1 retrieves a single measurement per cow.

The outer join preserves cows without available
weight measurements.

Only one database query is executed by the
application, avoiding application-level N+1 queries.

## Historical Validation

Reference date: 2024-07-10.

| Metric | Result |
|---|---:|
| Eligible cows | 128 |
| Cows with weight | 128 |
| Cows without weight | 0 |
| Minimum latest weight (kg) | 452.36 |
| Maximum latest weight (kg) | 565.79 |
| Average latest weight (kg) | 547.54 |
| Weights from previous days | 2 |

Oldest latest measurement:

    2024-07-09T14:00:00Z

Newest latest measurement:

    2024-07-10T22:00:00Z

All 128 repository results were independently
validated against a PostgreSQL DISTINCT ON query.

Both measurement values and timestamps matched.

## Historical Boundary Validation

| Date | Eligible cows | Available | Missing | Previous days |
|---|---:|---:|---:|---:|
| 1900-01-01 | 0 | 0 | 0 | 0 |
| 2020-07-10 | 60 | 0 | 60 | 0 |
| 2020-07-11 | 60 | 1 | 59 | 0 |
| 2022-07-10 | 128 | 60 | 68 | 0 |
| 2024-07-10 | 128 | 128 | 0 | 2 |
| 2024-07-11 | 128 | 128 | 0 | 31 |
| 2024-07-12 | 128 | 128 | 0 | 128 |

Results for 2024-07-11 and 2024-07-12 were identical,
confirming historical weight retrieval after the
last available measurement date.

No future measurements were returned.

## Performance Validation

Dataset size: 551182 persisted measurements.

| Metric | Result |
|---|---:|
| Repository duration | 19.80 ms |
| PostgreSQL planning time | 1.313 ms |
| PostgreSQL execution time | 1.984 ms |
| Execution shared buffer hits | 1245 |
| Incremental sort peak memory | 25 kB |
| Final sort memory | 32 kB |
| Sensor memoization hits | 356 |
| Sensor memoization misses | 182 |
| Sensor memoization memory | 19 kB |

The execution plan includes:

- Nested Loop Left Join.
- Limit.
- Incremental Sort.
- Index Scan Backward.
- Memoize.
- Index Scan on sensors.
- Final Sort.

The query uses the existing index:

    ix_measurements_cow_timestamp

No additional indexes were required for the
tested workload.

## Automated Tests

Six additional repository tests cover:

- Latest weight retrieval.
- Missing weight measurements.
- Historical weight retrieval.
- Multiple cows.
- Empty eligible cow population.
- PostgreSQL query construction.

| Metric | Result |
|---|---:|
| Application unit tests | 210 |
| Reporting repository tests | 12 |
| Covered statements | 481 |
| Covered branches | 34 |
| Statement coverage | 100% |
| Branch coverage | 100% |

Ruff and Mypy validations passed.

## Limitations

Performance measurements were obtained from
a local Docker Compose environment with cached
database pages.

Historical weight availability does not guarantee
that the measurement is sufficiently recent
for health assessment.

Weight freshness and minimum historical coverage
will be evaluated by the health indicator service.

Production scalability requires additional
benchmarking.

## Conclusion

Latest cow weight retrieval was successfully
implemented and independently validated.

No additional dependencies, database migrations
or infrastructure changes were required.
