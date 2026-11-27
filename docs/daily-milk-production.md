# Daily Milk Production Aggregation

## Overview

The reporting repository calculates daily recorded
milk production per eligible cow directly in PostgreSQL.

## Implementation

Components:

- reporting/periods.py
- reporting/results.py
- repositories/reporting.py

The repository returns immutable, typed
DailyMilkProduction results.

Each result contains:

- Cow identifier.
- Daily recorded milk production.
- Milk measurement count.
- Average milk volume per measurement.

## Business Rules

- Reporting dates use UTC.
- Daily intervals use inclusive start and exclusive end.
- Only sensors with unit L are included.
- Cows born after the reporting date are excluded.
- Valid zero measurements are included.
- Missing production is represented by null.
- Missing measurement counts are represented by zero.
- Results are ordered by cow identifier.

## Query Architecture

The query uses a grouped subquery containing SUM,
COUNT and AVG aggregations.

A LEFT OUTER JOIN preserves eligible cows without
milk measurements.

COALESCE is applied only to the measurement count.

The repository executes one database query,
avoiding N+1 queries and raw measurement transfers.

## Historical Validation

Reference date: 2024-07-10.

| Metric | Expected | Actual |
|---|---:|---:|
| Eligible cows | 128 | 128 |
| Cows with milk data | 126 | 126 |
| Cows without milk data | 2 | 2 |
| Milk measurements | 399 | 399 |
| Recorded milk production (L) | 1893.78 | 1893.78 |

Results match independent SQL aggregations.

## Missing Data Validation

| Date | Eligible cows | Missing milk data |
|---|---:|---:|
| 1900-01-01 | 0 | 0 |
| 2024-07-10 | 128 | 2 |
| 2024-07-12 | 128 | 128 |

Missing production values and averages are null.
Measurement counts are zero.

## Performance Validation

Dataset size: 551182 persisted measurements.

| Metric | Result |
|---|---:|
| Repository duration | 20.67 ms |
| PostgreSQL planning time | 1.403 ms |
| PostgreSQL execution time | 0.683 ms |
| Measurements accessed | 749 |
| Milk measurements aggregated | 399 |
| Aggregation memory | 64 kB |
| Sort memory | 32 kB |
| Execution shared buffer hits | 56 |

The query uses ix_measurements_timestamp.

The execution plan includes:

- Index Scan.
- Hash Join.
- Hash Aggregate.
- Hash Left Join.
- Sort.

No additional database indexes are required
for the tested workload.

## Automated Tests

Eight reporting period tests cover calendar boundaries,
leap years and daylight saving independence.

Six repository tests cover:

- Normal milk production.
- Recorded zero production.
- Missing data.
- Multiple cows.
- Empty results.
- PostgreSQL query construction.

Total application unit tests: 204.

Statement and branch coverage: 100 percent.

Ruff and Mypy validations passed.

## Limitations

Performance results represent a single local
Docker Compose environment with cached database pages.

Floating-point precision artifacts may occur.
Presentation-level rounding will be applied when
rendering reports.

Missing sensor readings may cause recorded production
to underestimate actual daily production.

Extreme reporting dates will be addressed when
defining API date validation.

## Conclusion

Daily milk production aggregation was successfully
implemented and validated against historical data.

No additional dependencies, database migrations
or infrastructure changes were required.
