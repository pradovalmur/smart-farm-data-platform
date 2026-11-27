# Reporting REST API

## Overview

The reporting API exposes consolidated daily analytical
reports through a typed REST endpoint.

It reuses the existing reporting service, repositories,
health indicators and read-only transactional sessions.

No analytical business logic is duplicated in the API layer.

## Endpoint

    GET /reports/daily?date=2024-07-10

The date query parameter is required and must follow
the YYYY-MM-DD format.

### Example

    curl -fsS "http://localhost:8000/reports/daily?date=2024-07-10"

Interactive API documentation:

    http://localhost:8000/docs

OpenAPI specification:

    http://localhost:8000/openapi.json

## Components

- api/routers/reporting.py
- api/main.py
- schemas/reporting.py
- reporting/validation.py
- services/reporting.py
- database/reporting.py

## Response Contract

The response contains:

- report_date
- generated_at
- summary
- cows

The summary contains consolidated herd statistics.

Each cow includes:

- Unique cow identifier and name.
- Daily milk production.
- Milk measurement count.
- Average milk per measurement.
- Latest recorded weight and timestamp.
- Rolling 30-day average weight.
- Rolling weight measurement count and coverage.
- Combined health status.
- Individual health indicators.
- Data quality warnings.

Pydantic response schemas provide explicit serialization
and OpenAPI documentation.

Missing values remain null.
Recorded zero values remain zero.
Timestamps are serialized in UTC.
Analytical precision is preserved in JSON responses.

## Date Validation

Supported date range:

| Boundary | Value |
|---|---|
| Minimum | 0001-01-30 |
| Maximum | 9999-12-30 |

These boundaries prevent datetime arithmetic overflow
when constructing historical analytical intervals.

The date validator is independent of FastAPI and can
be reused by dashboard and CLI interfaces.

Invalid dates are rejected before opening a database session.

## HTTP Status Codes

| Status | Description |
|---|---|
| 200 | Report successfully generated |
| 422 | Missing or invalid reporting date |
| 503 | Reporting database unavailable |
| 500 | Unexpected internal error |

Valid dates without measurements return HTTP 200.

Valid dates without eligible cows return an empty collection
and zero summary counts, with null analytical aggregates.

Database connectivity errors are handled without exposing
internal database exception details to the client.

## Transactional Consistency

Each report is generated using a dedicated transaction:

    REPEATABLE READ
    READ ONLY

The reporting service executes five analytical queries
without application-level N+1 queries.

The transaction is closed before response serialization.

## Real Dataset Validation

Reference date: 2024-07-10.

| Metric | Result |
|---|---:|
| HTTP status | 200 |
| Eligible cows | 128 |
| Cows with milk data | 126 |
| Cows with latest weight | 128 |
| Cows with rolling weight | 128 |
| Total milk production (L) | 1893.78 |
| Milk measurements | 399 |
| Average latest weight (kg) | 547.539765625 |
| Health alerts | 3 |
| No health alerts | 123 |
| Insufficient health data | 2 |
| Data quality warnings | 36 |
| Unique cow identifiers | 128 |
| Response size | 130.18 KiB |
| HTTP response time | 22.13 ms |

All analytical results matched the previously validated
consolidated reporting service.

## Historical Validation

| Date | Cows | Milk (L) | Health alerts | Quality warnings |
|---|---:|---:|---:|---:|
| 1900-01-01 | 0 | null | 0 | 0 |
| 2020-07-10 | 60 | null | 0 | 0 |
| 2020-07-11 | 60 | 9.36 | 0 | 0 |
| 2022-07-10 | 128 | 892.94 | 0 | 13 |
| 2024-07-10 | 128 | 1893.78 | 3 | 36 |
| 2024-07-11 | 128 | 788.84 | 5 | 111 |
| 2024-07-12 | 128 | null | 3 | 128 |
| 2024-08-10 | 128 | null | 0 | 0 |

All eight historical scenarios returned HTTP 200
and matched expected analytical results.

## Runtime Date Validation

The following cases were validated:

- Missing date parameter.
- Empty date parameter.
- Invalid text.
- Invalid calendar date.
- Non-padded date format.
- Alternative date format.
- Datetime instead of date.
- Unix timestamp instead of date.
- Invalid calendar year.
- Date below the supported minimum.
- Date above the supported maximum.

All invalid requests returned HTTP 422.

Both supported calendar boundaries returned HTTP 200.

## Database Failure and Recovery

PostgreSQL was temporarily stopped during runtime validation.

Observed behavior:

1. API liveness remained available.
2. API readiness returned HTTP 503.
3. Reporting endpoint returned HTTP 503.
4. PostgreSQL was restarted.
5. API readiness recovered.
6. Reporting endpoint returned HTTP 200.
7. Previously persisted analytical results were preserved.

No API restart was required.

## Automated Tests

Twenty-eight additional unit tests were implemented.

| Metric | Result |
|---|---:|
| Application unit tests | 334 |
| Reporting endpoint tests | 20 |
| Reporting date validation tests | 8 |
| Covered statements | 761 |
| Covered branches | 48 |
| Statement coverage | 100% |
| Branch coverage | 100% |

Ruff formatting, linting and Mypy passed.

## Performance and Scalability

The endpoint was validated using 551182 persisted
measurements and 128 registered cows.

The observed HTTP response time was 22.13 ms,
including analytical processing and JSON serialization.

This measurement represents a single local execution,
not a production performance benchmark.

The endpoint currently returns all eligible cows.

For substantially larger herds, pagination, filtering,
compression and asynchronous report generation should
be evaluated according to actual requirements.

## Limitations

- Health indicators are heuristics, not veterinary diagnoses.
- The complete report is generated synchronously.
- Response size increases with herd size.
- Concurrent ingestion consistency requires a dedicated
  integration test in Task #71.
- Production authentication and authorization are not
  implemented by this reporting endpoint.

## Conclusion

The consolidated analytical reporting service is now
available through a validated REST API.

No additional dependencies, database migrations
or infrastructure changes were required.
