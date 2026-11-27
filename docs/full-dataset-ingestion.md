# Full Dataset Ingestion and Validation

## Overview

This document describes the full dataset ingestion,
performance validation, data quality assessment and
idempotency verification performed during Sprint 2.

## Source Datasets

| Dataset | Records |
|---|---:|
| Cows | 128 |
| Sensors | 200 |
| Measurements | 563627 |
| Total | 563955 |

## Execution Configuration

| Parameter | Value |
|---|---:|
| Concurrent workers | 20 |
| Parquet batch size | 1000 |
| Internal queue size | 40 |
| HTTP timeout (seconds) | 30 |
| Maximum retry attempts | 4 |
| Measurement limit | Unlimited |

All records were submitted individually through
the REST API using the asynchronous simulator.

## Execution Results

| Metric | Initial ingestion | Full replay |
|---|---:|---:|
| Measurements processed | 563627 | 563627 |
| Measurements created | 550206 | 0 |
| Measurements existing | 976 | 551182 |
| Measurements accepted | 551182 | 551182 |
| Measurements rejected | 12445 | 12445 |
| Operational failures | 0 | 0 |
| HTTP attempts (all stages) | 563957 | 563961 |
| Retries | 2 | 6 |
| Completion rate | 100% | 100% |
| Acceptance rate | 97.79% | 97.79% |
| Rejection rate | 2.21% | 2.21% |
| Total duration (seconds) | 1012.367 | 1036.571 |
| Measurement throughput (records/s) | 557.17 | 544.16 |
| Exit code | 0 | 0 |

## Execution Identification

Initial ingestion:

- Execution ID: 8a138e21-f62d-433f-bcb1-6e8c2bf1544b
- Started: 2026-11-26T18:14:22Z
- Finished: 2026-11-26T18:31:15Z

Full replay:

- Execution ID: 9b0f9db4-7d77-4be0-a37f-406764517f8e
- Started: 2026-11-27T01:11:21Z
- Finished: 2026-11-27T01:28:37Z

## Data Quality

All expected business validation rules were enforced.

| Rejection reason | Records |
|---|---:|
| Zero weight | 5627 |
| Negative values | 3425 |
| Null values | 3393 |
| Total | 12445 |

Zero milk production is considered a valid measurement.

A total of 1391 zero milk measurements were persisted.

No invalid measurements were persisted.

## Sensor Data Quality Analysis

Four weight sensors contain exclusively invalid
measurements in the original dataset.

| Sensor ID | Total | Valid | Rejected |
|---|---:|---:|---:|
| 3459d3dd-b662-40eb-931e-931701cbeef7 | 2777 | 0 | 2777 |
| 91440d7d-8a85-4f13-92f1-0225add2e538 | 2753 | 0 | 2753 |
| 74932a2e-fb29-4d57-bdff-1acfafb71398 | 2879 | 0 | 2879 |
| a8d52b06-a042-4e13-91a1-5e86efa2ff17 | 2703 | 0 | 2703 |
| Total | 11112 | 0 | 11112 |

These sensors account for approximately 89.29 percent
of all rejected measurements.

All four sensors remain registered in the database.

The absence of valid measurements indicates a data
quality anomaly but does not establish a physical
sensor failure.

## Sensor Coverage

| Sensor type | Registered | With valid measurements |
|---|---:|---:|
| Milk | 106 | 106 |
| Weight | 94 | 90 |
| Total | 200 | 196 |

All 128 cows have valid measurements of both types.

## Persisted Data Statistics

| Metric | Milk (L) | Weight (kg) |
|---|---:|---:|
| Measurements | 297206 | 253976 |
| Distinct cows | 128 | 128 |
| Active sensors with valid measurements | 106 | 90 |
| Minimum value | 0 | 452.36 |
| Maximum value | 5 | 570.18 |
| Average value | 4.73 | 549.86 |

Historical measurement coverage:

- Earliest: 2020-07-11T10:00:00Z
- Latest: 2024-07-11T10:00:00Z

## Database Storage

| Metric | Size |
|---|---:|
| PostgreSQL database | 153 MB |
| Measurements table including indexes after initial ingestion | 145 MB |

## Idempotency Validation

The complete source dataset was processed twice
during the full-scale validation.

The initial execution resumed ingestion from
976 previously persisted measurements.

The replay created zero additional measurements.

Independent PostgreSQL queries confirmed:

| Metric | Before replay | After replay |
|---|---:|---:|
| Cows | 128 | 128 |
| Sensors | 200 | 200 |
| Measurements | 551182 | 551182 |
| Milk measurements | 297206 | 297206 |
| Weight measurements | 253976 | 253976 |
| Duplicate groups | 0 | 0 |
| Invalid measurements | 0 | 0 |
| Database size | 153 MB | 153 MB |

Full-scale ingestion idempotency was successfully
validated.

## Performance and Resilience

Measurement throughput remained above 540 records
per second during both full-scale executions.

All retry attempts were recovered without permanent
operational failures.

No concurrency tuning was required for this workload.

These results represent a local Docker Compose
environment and should not be interpreted as a
production capacity benchmark.

## Acceptance Criteria

- Complete dataset processing: PASSED.
- Expected accepted record count: PASSED.
- Expected rejected record count: PASSED.
- Database persistence: PASSED.
- Business validation rules: PASSED.
- Duplicate prevention: PASSED.
- Full-scale idempotency: PASSED.
- Retry recovery: PASSED.
- JSON reporting: PASSED.
- Sensor data quality investigation: PASSED.

## Limitations

Performance measurements were obtained from a
single local environment.

Production scalability, sustained multi-farm
workloads and resource saturation require
additional benchmarking.

## Conclusion

The sensor data ingestion platform successfully
processed the complete historical dataset.

The database now contains 551182 valid measurements
associated with 128 cows and 200 registered sensors.

The platform is ready for Sprint 3, covering
data processing, analytical queries and reporting.
