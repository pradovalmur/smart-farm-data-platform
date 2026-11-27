# Assignment Requirements and Compliance

## Reference

NNDAP Data Engineering Assignment.

The objective is to automate cattle sensor ingestion,
persistent storage and daily analytical reporting.

## Requirements Traceability

| Requirement | Implementation | Status |
|---|---|---|
| POST /cows/{id} | FastAPI cow registration endpoint | Implemented |
| GET /cows/{id} | Cow details and latest sensor measurement | Implemented |
| Sensor measurement ingestion | POST /measurements | Implemented |
| Process all three datasets | Standalone Parquet simulator | Validated |
| Individual API submission | Asynchronous HTTP client | Validated |
| Daily milk production per cow | Daily milk aggregation | Validated |
| Current cow weight | Latest valid weight query | Validated |
| Last 30 days average weight | Rolling weight aggregation | Validated |
| Potential illness detection | Health indicator service | Validated |
| Daily reporting | CLI and scheduler-compatible wrapper | Implemented |
| Historical reporting | REST API, dashboard and CLI | Validated |
| Manual report invocation | CLI and Makefile | Validated |
| Persistent storage | PostgreSQL and Docker volume | Validated |
| Null and negative value handling | Runtime validation and database constraints | Validated |
| Runtime type validation | Pydantic | Validated |
| Software engineering best practices | CI/CD, linting, typing and testing | Validated |
| European-scale architecture | Production architecture documentation | Pending final review |
| Codebase delivery | Final repository release | Pending |

## Data Validation Assumptions

Null measurements are rejected because their values
cannot be reliably inferred.

Negative milk and weight measurements are rejected
because these physical quantities cannot be negative.

Zero milk production is considered a valid observation.

Zero cattle weight is considered invalid.

Missing observations are not replaced with zero.

Milk measurements are interpreted as individual
production quantities rather than cumulative
sensor counters.

Weight measurements represent individual observations.

All analytical reporting intervals use UTC.

Historical reports use measurement event time.

Cows are eligible for reporting on or after their
registered birthdate.

## Dataset Validation

| Metric | Result |
|---|---:|
| Cow records | 128 |
| Sensor records | 200 |
| Source measurement records | 563627 |
| Total source records | 563955 |
| Accepted measurements | 551182 |
| Rejected measurements | 12445 |
| Operational ingestion failures | 0 |

All source records were processed individually
through the REST API.

Rejected measurements were excluded according to
the documented validation rules.

Dataset replay was validated without creating
duplicate measurements.

## Reference Reporting Results

Reporting date: 2024-07-10.

| Metric | Result |
|---|---:|
| Eligible cows | 128 |
| Daily milk production (L) | 1893.78 |
| Milk measurements | 399 |
| Average latest weight (kg) | 547.54 |
| Health alerts | 3 |
| No health alerts | 123 |
| Insufficient health data | 2 |
| Data quality warnings | 36 |

## Bonus Requirement

Potential health anomalies are identified using:

- Weight reduction against rolling historical weight.
- Milk production reduction against historical production.

Measurement coverage degradation is tracked
separately as a data quality indicator.

Thresholds are configurable.

These indicators are analytical heuristics
and do not constitute veterinary diagnoses.

## Daily Reporting Strategy

The reporting CLI generates reports for an
explicit date or the previous UTC day.

A scheduler-compatible wrapper provides atomic
publication, concurrency protection and failure handling.

Manual report invocation satisfies the assignment.

Production scheduling can be implemented using
cron or Kubernetes CronJobs.

The actual daily scheduler has not been activated.

## Software Quality

| Metric | Result |
|---|---:|
| Application unit tests | 389 |
| Simulator unit tests | 393 |
| Simulator integration tests | 10 |
| Application Python coverage | 100% |
| Simulator Python coverage | 100% |
| Analytical queries per report | 5 |
| Observed SQL commands per report | 6 |
| Local median reporting latency (ms) | 10.470 |
| Local P95 reporting latency (ms) | 11.120 |

Additional integration validations cover persistence,
database constraints, API contracts, reporting
consistency and concurrent database writes.

## Additional Features

- Responsive reporting dashboard.
- JSON, CSV and text report exports.
- Concurrent sensor ingestion.
- Idempotent record registration.
- Configurable retry policies.
- Structured ingestion execution reports.
- Container security hardening.
- Automated vulnerability scanning.
- Software Bill of Materials.
- Continuous integration.

## Limitations

The current deployment targets a single farm.

Production multi-tenancy, authentication,
distributed ingestion and European-scale
capacity testing remain future considerations.

Local benchmarks are not production
performance guarantees.

JavaScript interactions have been manually validated.

## Conclusion

All mandatory functional requirements and the
optional health monitoring requirement have
been implemented.

Final delivery requires clean environment validation,
consolidated documentation, production scalability
review and repository release.
