# Rolling 30-Day Average Weight

## Overview

The reporting repository calculates the average
valid weight per eligible cow over a rolling
30-calendar-day interval.

## Implementation

Components:

- reporting/periods.py
- reporting/results.py
- repositories/reporting.py

The repository returns immutable
RollingAverageWeight results containing:

- Cow identifier.
- Average weight in kilograms.
- Measurement count.
- Distinct measurement days.

## Business Rules

- All reporting intervals use UTC.
- The reporting date is included in the interval.
- Only sensors with unit kg are included.
- Weight measurements must be strictly positive.
- The average is calculated across individual
  measurements rather than daily averages.
- Partial historical coverage is allowed.
- Missing averages are represented by null.
- Missing measurement and day counts are zero.
- Cows born after the reporting date are excluded.

The interval uses half-open boundaries:

    [report_date - 29 days, report_date + 1 day)

## Query Architecture

The query uses PostgreSQL aggregations:

- AVG for average weight.
- COUNT for measurement count.
- COUNT DISTINCT for measurement days.

Measurement dates are explicitly converted to UTC
when calculating distinct calendar days.

Timestamp filtering uses the original measured_at
column to preserve index utilization.

A LEFT OUTER JOIN preserves eligible cows without
historical measurements.

Only one database query is executed.

## Historical Validation

Reference date: 2024-07-10.

Period start: 2024-06-11T00:00:00Z.
Period end: 2024-07-11T00:00:00Z (exclusive).

| Metric | Result |
|---|---:|
| Eligible cows | 128 |
| Cows with weight data | 128 |
| Cows without weight data | 0 |
| Total weight measurements | 10270 |
| Minimum individual average (kg) | 500.69 |
| Maximum individual average (kg) | 565.02 |
| Mean of individual averages (kg) | 548.55 |
| Minimum coverage days | 17 |
| Maximum coverage days | 30 |
| Average coverage days | 29.09 |
| Cows with at least seven measurement days | 128 |

All 128 repository results matched independent
SQL calculations.

Measurement counts and distinct day counts
matched exactly.

Floating-point averages were compared using
a relative tolerance of 1e-10.

## Historical Boundary Validation

| Date | Eligible | Available | Missing | Sufficient history |
|---|---:|---:|---:|---:|
| 1900-01-01 | 0 | 0 | 0 | 0 |
| 2020-07-10 | 60 | 0 | 60 | 0 |
| 2020-07-11 | 60 | 1 | 59 | 0 |
| 2020-07-20 | 61 | 1 | 60 | 1 |
| 2022-07-10 | 128 | 60 | 68 | 60 |
| 2024-07-10 | 128 | 128 | 0 | 128 |
| 2024-07-11 | 128 | 128 | 0 | 128 |
| 2024-07-12 | 128 | 128 | 0 | 128 |
| 2024-08-09 | 128 | 97 | 31 | 0 |
| 2024-08-10 | 128 | 0 | 128 | 0 |

Sufficient history in this table means at least
seven distinct measurement days.

On 2024-08-09, the rolling interval includes the
last available measurement date, 2024-07-11.

On 2024-08-10, the complete historical dataset
falls outside the rolling interval.

## Performance Validation

Dataset size: 551182 persisted measurements.

| Metric | Result |
|---|---:|
| Repository duration | 28.03 ms |
| PostgreSQL planning time | 1.168 ms |
| PostgreSQL execution time | 9.736 ms |
| Weight measurements aggregated | 10270 |
| Execution shared buffer hits | 1368 |
| Aggregation sort memory | 1107 kB |

The execution plan includes:

- Index Scan.
- Hash Join.
- Sort.
- GroupAggregate.
- Merge Left Join.

The existing index ix_measurements_timestamp
was used successfully.

No additional indexes were required for the
tested workload.

## Analytical Query Performance

| Query | PostgreSQL | Repository |
|---|---:|---:|
| Daily milk production | 0.683 ms | 20.67 ms |
| Latest cow weight | 1.984 ms | 19.80 ms |
| Rolling average weight | 9.736 ms | 28.03 ms |

These measurements represent individual executions,
not repeated statistical benchmarks.

## Automated Tests

Five additional period tests validate:

- Month boundaries.
- Year boundaries.
- Leap years.
- UTC boundaries.
- Exact 30-day duration.

Six additional repository tests validate:

- Weight aggregation.
- Missing data.
- Partial historical coverage.
- Multiple cows.
- Empty eligible cow population.
- PostgreSQL query construction.

| Metric | Result |
|---|---:|
| Application unit tests | 221 |
| Reporting period tests | 13 |
| Reporting repository tests | 18 |
| Covered statements | 496 |
| Covered branches | 34 |
| Statement coverage | 100% |
| Branch coverage | 100% |

Ruff and Mypy validations passed.

## Limitations

Performance measurements were obtained from
a local Docker Compose environment with cached
database pages.

Weight averages are measurement-weighted rather
than equally weighted across calendar days.

Historical coverage does not guarantee that the
latest measurement is sufficiently recent.

Health indicator eligibility will be evaluated
separately by the health indicator service.

Extreme reporting dates require validation before
constructing reporting intervals.

## Conclusion

The rolling 30-day average weight aggregation
was successfully implemented and independently
validated against the historical dataset.

All three core reporting metrics are now implemented.

No additional dependencies, database migrations
or infrastructure changes were required.
