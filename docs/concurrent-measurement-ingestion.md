# Concurrent Measurement Ingestion

## Overview

The MeasurementIngestionService implements bounded
concurrent ingestion of sensor measurements through
the Smart Farm REST API.

It integrates incremental Parquet reading, payload
serialization, asynchronous HTTP communication
and configurable retry policies.

## Architecture

The ingestion service uses a producer-consumer model
with structured concurrency through asyncio.TaskGroup.

- One producer reads source records incrementally.
- A bounded asyncio.Queue provides backpressure.
- A fixed number of workers processes measurements.
- Each worker applies independent retry policies.
- A shared HTTP client manages connection pooling.

The simulator does not access PostgreSQL directly.

## Configuration

| Parameter | Default |
|---|---:|
| INGESTION_CONCURRENCY | 20 |
| BATCH_SIZE | 1000 |
| Queue capacity | 40 |
| Maximum HTTP connections | 20 |

Queue capacity is calculated as twice the number
of configured workers.

The producer waits when the queue reaches capacity.

Memory consumption is bounded by the queue, active
workers, the producer's current record and the
Parquet reader's internal batch buffers.

## Measurement Processing

Every source measurement is processed individually.

Null, negative and zero values are preserved during
serialization and submitted to the API.

Business validation remains the responsibility
of the Smart Farm API.

## Response Classification

| Response | Outcome |
|---|---|
| HTTP 201 | Created |
| HTTP 200 | Existing |
| HTTP 400 or 422 | Rejected |
| HTTP 409 | Conflict |
| HTTP 404 | Reference not found |
| Other responses | HTTP error |
| Serialization failure | Serialization error |
| Exhausted transport retries | Transport error |

Business rejections are distinguished from
unexpected operational failures.

## Execution Results

MeasurementIngestionResult exposes:

- Total processed records.
- Created measurements.
- Existing measurements.
- Rejected measurements.
- Conflicts.
- Missing references.
- Serialization errors.
- Transport errors.
- HTTP errors.
- Total attempts and retries.
- Accepted and failed records.
- Accounted records.
- Overall execution status.

A successful execution accounts for every processed
record without unexpected operational failures.

## Cancellation and Resource Management

Asyncio TaskGroup coordinates producer and worker
execution and cancellation.

Fatal errors cancel remaining tasks.

Dataset iterators are explicitly closed.

HTTP client resources are managed by the caller.

## Controlled Ingestion

The ingest method accepts an optional record limit.

This enables controlled validation without processing
the entire source dataset.

A limit of None processes the complete dataset.

## Real Infrastructure Validation

A sample of 1000 measurements was processed twice
against the Docker Compose environment.

| Metric | First execution | Second execution |
|---|---:|---:|
| Processed | 1000 | 1000 |
| Created | 976 | 0 |
| Existing | 0 | 976 |
| Rejected | 24 | 24 |
| Operational failures | 0 | 0 |
| Retries | 0 | 0 |
| Duration (seconds) | 1.762 | 1.943 |
| Throughput (records/s) | 567.66 | 514.75 |

## PostgreSQL Validation

| Metric | Result |
|---|---:|
| Persisted measurements | 976 |
| Milk measurements | 522 |
| Weight measurements | 454 |
| Duplicate groups | 0 |
| Invalid persisted measurements | 0 |

Repeated ingestion did not create duplicate measurements.

## Expected Full Dataset Results

| Category | Expected records |
|---|---:|
| Total measurements | 563627 |
| Accepted measurements | 551182 |
| Rejected measurements | 12445 |

These figures are based on source dataset analysis.

Full dataset ingestion and performance validation
will be completed in Task 51.

## Automated Validation

- 34 measurement ingestion tests.
- 5 measurement result tests.
- 39 new automated tests.
- 294 total simulator tests.
- 190 Smart Farm tests.
- 484 total automated tests.
- 100 percent simulator statement coverage.
- 100 percent simulator branch coverage.
- Ruff and Mypy passed.

Tests include bounded concurrency, backpressure,
retry recovery, cancellation, error classification,
payload preservation and idempotency.

## Next Steps

Task 48 will implement ingestion metrics and reporting,
including execution duration, throughput and structured
summaries of registration and measurement outcomes.
