# Consolidated Reporting Service

## Overview

The consolidated reporting service combines individual
analytical results and health assessments into a single
daily report for a selected UTC reporting date.

The service provides a reusable foundation for:

- REST API.
- Reporting dashboard.
- Command-line report generation.
- Scheduled reporting.

## Components

- reporting/report.py
- reporting/results.py
- repositories/reporting.py
- services/reporting.py
- services/health_indicators.py
- database/reporting.py

## Domain Models

### CowDailyReport

Contains individual cow identification, milk production,
latest weight, rolling weight statistics, health indicators
and data quality indicators.

### DailyReportSummary

Contains aggregate statistics for the eligible herd,
including milk production, weight availability,
health alerts and data quality warnings.

### DailyReport

Contains the selected reporting date, UTC generation
timestamp, consolidated summary and immutable collection
of individual cow reports.

## Query Architecture

The service executes five analytical queries:

1. Eligible cows.
2. Daily milk production.
3. Latest cow weight.
4. Rolling 30-day average weight.
5. Historical seven-day milk baseline.

Results are correlated using cow UUIDs.

Cow names are not assumed to be unique.

Inconsistent cow populations across analytical queries
are detected and rejected.

The query count is independent of herd size,
avoiding application-level N+1 queries.

## Aggregation Rules

- Missing values remain null.
- Recorded zero milk production remains zero.
- Missing measurements are excluded from averages.
- Milk production totals use math.fsum.
- Average latest weight includes available weights only.
- Health and data quality indicators remain independent.
- Empty reports contain zero counts and null aggregates.

## Transactional Consistency

Reporting uses a dedicated read-only transaction with:

    REPEATABLE READ
    READ ONLY

All analytical queries share a consistent database snapshot.

Transaction and session lifecycle management are handled
by a reusable reporting_session context manager.

Standard ingestion sessions remain configured with:

    READ COMMITTED
    READ WRITE

Runtime validation confirmed:

- Repeatable read reporting isolation.
- Read-only reporting transactions.
- Write operations rejected with SQLSTATE 25006.
- Standard session isolation remains unchanged.

## Historical Dataset Validation

Reference date: 2024-07-10.

| Metric | Result |
|---|---:|
| Eligible cows | 128 |
| Cows with milk data | 126 |
| Cows with latest weight | 128 |
| Cows with rolling weight data | 128 |
| Recorded milk production (L) | 1893.78 |
| Milk measurements | 399 |
| Average latest weight (kg) | 547.539765625 |
| Health alerts | 3 |
| No health alerts | 123 |
| Insufficient health data | 2 |
| Data quality warnings | 36 |

### Health Alerts

| Cow | Weight reduction |
|---|---:|
| Joanne #6 | 9.65% |
| Anne #4 | 7.52% |
| Stacy #9 | 9.65% |

All consolidated results matched previously validated
individual analytical results.

## Historical Boundary Validation

| Date | Cows | Milk (L) | Rolling weight available | Health alerts | Insufficient data | Quality warnings |
|---|---:|---:|---:|---:|---:|---:|
| 1900-01-01 | 0 | null | 0 | 0 | 0 | 0 |
| 2020-07-10 | 60 | null | 0 | 0 | 60 | 0 |
| 2020-07-11 | 60 | 9.36 | 1 | 0 | 60 | 0 |
| 2022-07-10 | 128 | 892.94 | 60 | 0 | 68 | 13 |
| 2024-07-10 | 128 | 1893.78 | 128 | 3 | 2 | 36 |
| 2024-07-11 | 128 | 788.84 | 128 | 5 | 23 | 111 |
| 2024-07-12 | 128 | null | 128 | 3 | 125 | 128 |
| 2024-08-10 | 128 | null | 0 | 0 | 128 | 0 |

All historical validation assertions passed.

## Performance

Dataset size: 551182 persisted measurements.

| Metric | Result |
|---|---:|
| Eligible cows | 128 |
| Analytical SELECT queries | 5 |
| Observed SQL statements | 6 |
| Report generation duration | 35.77 ms |

The observed SQL statements include five analytical
queries and one transaction configuration statement.

Performance was measured in a local Docker Compose
environment and represents a single execution.

## Automated Tests

Fifteen additional unit tests were implemented:

- Three eligible cow repository tests.
- Ten consolidated reporting service tests.
- Two reporting session tests.

| Metric | Result |
|---|---:|
| Application unit tests | 306 |
| Reporting repository tests | 26 |
| Reporting service tests | 10 |
| Reporting session tests | 2 |
| Covered statements | 673 |
| Covered branches | 46 |
| Statement coverage | 100% |
| Branch coverage | 100% |

Ruff formatting, linting and Mypy passed.

## Limitations

- Concurrent ingestion snapshot behavior requires
  a dedicated integration test in Task #71.
- Reporting callers must use reporting_session
  to guarantee transactional consistency.
- Historical reports reflect currently persisted
  measurements according to their event timestamps.
- Extreme reporting dates require input validation.
- Health indicators are heuristics, not diagnoses.
- Production-scale performance benchmarking remains
  necessary.

## Conclusion

The consolidated reporting service was implemented
and validated against the historical dataset.

All required analytical metrics and health indicators
are now accessible through a single reporting service.

No additional dependencies, database migrations
or infrastructure changes were required.
