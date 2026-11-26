# Cow and Sensor Registration

## Overview

The RegistrationService coordinates reference entity
registration before measurement ingestion.

It integrates the Parquet dataset reader, payload serializer,
asynchronous HTTP client and retry executor.

## Components

- ingestion/registration.py: Registration orchestration.
- ingestion/results.py: Registration result models.

## Registration Flow

1. Read source records incrementally from Parquet.
2. Serialize records into API-compatible payloads.
3. Submit individual HTTP requests.
4. Apply retry policies when required.
5. Classify and record registration outcomes.

Cows and sensors are registered sequentially.

The simulator does not access the database directly.

## Supported Operations

| Method | Description |
|---|---|
| register_cows | Register all source cows |
| register_sensors | Register all source sensors |
| register_all | Register both reference datasets |

## Response Handling

| Response | Outcome |
|---|---|
| HTTP 201 | Created |
| HTTP 200 | Existing |
| HTTP 400 or 422 | Rejected |
| HTTP 409 | Conflict |
| Other unsuccessful responses | HTTP error |
| Serialization failure | Serialization error |
| Exhausted transport retries | Transport error |

Individual registration failures are recorded without
interrupting subsequent records.

Dataset read failures, non-retryable transport exceptions
and asynchronous cancellation propagate to the caller.

## Registration Metrics

RegistrationResult exposes:

- Total processed records.
- Created entities.
- Existing entities.
- Rejected records.
- Conflicts.
- Serialization errors.
- Transport errors.
- HTTP errors.
- Total attempts.
- Total retries.
- Successful and failed record counts.
- Overall success status.

ReferenceRegistrationResult combines cow and sensor
registration results.

## Idempotency

Repeated execution does not create duplicate entities.

Existing entities with compatible data return HTTP 200.
Conflicting entity data returns HTTP 409.

## Real Infrastructure Validation

Validation was performed against the Docker Compose
environment using the original Parquet datasets.

| Metric | First execution | Second execution |
|---|---:|---:|
| Cows created | 128 | 0 |
| Cows existing | 0 | 128 |
| Sensors created | 200 | 0 |
| Sensors existing | 0 | 200 |
| Total successful | 328 | 328 |
| Failures | 0 | 0 |
| Retries | 0 | 0 |
| Duration in seconds | 0.759 | 0.790 |

## PostgreSQL Validation

| Entity | Records |
|---|---:|
| Cows | 128 |
| Sensors | 200 |
| Milk sensors (L) | 106 |
| Weight sensors (kg) | 94 |
| Measurements | 0 |

Database counts confirmed that repeated registration
did not introduce duplicate entities.

## Automated Validation

- 8 registration result tests.
- 22 registration service tests.
- 30 new automated tests.
- 255 total simulator tests.
- 190 Smart Farm tests.
- 445 total automated tests.
- 100 percent simulator statement coverage.
- 100 percent simulator branch coverage.
- Ruff and Mypy passed.

## Design Considerations

Reference registration is sequential because the number
of reference entities is relatively small.

An empty dataset is treated as a successful operation
with zero processed records.

Dataset completeness checks remain a responsibility
of the ingestion orchestration layer.

Measurement ingestion should only begin after successful
reference entity registration.

## Next Steps

Task 47 will implement bounded concurrent measurement
ingestion using the existing HTTP and retry components.
