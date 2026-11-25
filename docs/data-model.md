# Database Data Model

## Overview

The Smart Farm Data Platform uses PostgreSQL and SQLAlchemy
to persist cattle information, sensor registrations and
historical measurements.

Database schema changes are managed exclusively through
Alembic migrations.

## Entity Relationship Diagram

```mermaid
erDiagram
    COWS ||--o{ MEASUREMENTS : has
    SENSORS ||--o{ MEASUREMENTS : produces

    COWS {
        UUID id PK
        VARCHAR name
        DATE birthdate
    }

    SENSORS {
        UUID id PK
        VARCHAR unit
    }

    MEASUREMENTS {
        BIGINT id PK
        UUID cow_id FK
        UUID sensor_id FK
        TIMESTAMPTZ measured_at
        DOUBLE value
        TIMESTAMPTZ ingested_at
    }
```

## Design Decisions

### Primary Keys

Cow and sensor identifiers preserve the UUIDs supplied
by the original datasets.

Measurements use a database-generated BIGINT identity
to provide an efficient internal identifier.

### Referential Integrity

Measurements reference existing cows and sensors.

Foreign keys use ON DELETE RESTRICT to prevent accidental
deletion of entities associated with historical measurements.

### Idempotency

The following natural key uniquely identifies a measurement:

    sensor_id, cow_id, measured_at

A database unique constraint prevents duplicate records
during ingestion retries.

Identical repeated measurements should be handled
idempotently by the service layer.

Conflicting values associated with the same natural key
should be rejected rather than silently overwritten.

This strategy assumes that a sensor cannot produce
distinct measurements for the same cow at the same instant.

### Timestamp Management

Source timestamps are Unix epoch seconds.

The ingestion process will convert these timestamps
into timezone-aware UTC datetime objects.

PostgreSQL stores measurements using TIMESTAMPTZ.

The measured_at field represents the original event time,
while ingested_at records the database insertion timestamp.

### Measurement Precision

DOUBLE PRECISION preserves the floating-point representation
used in the source dataset.

## Indexing Strategy

| Index | Purpose |
|---|---|
| ix_measurements_cow_timestamp | Cow history and latest measurement |
| ix_measurements_timestamp | Daily reporting and time-range filtering |
| uq_measurements_sensor_cow_timestamp | Idempotency and sensor lookup |

PostgreSQL automatically creates a unique index for
the measurement unique constraint.

## Source Dataset Analysis

| Dataset | Records |
|---|---:|
| Cows | 128 |
| Sensors | 200 |
| Measurements | 563627 |

### Sensor Distribution

| Unit | Sensors |
|---|---:|
| L | 106 |
| kg | 94 |

### Data Integrity

| Validation | Invalid records |
|---|---:|
| Duplicate cow identifiers | 0 |
| Duplicate sensor identifiers | 0 |
| Missing cow references | 0 |
| Missing sensor references | 0 |
| Invalid timestamps | 0 |
| Duplicate measurement natural keys | 0 |
| Conflicting measurement natural keys | 0 |
| Duplicate keys after UTC timestamp conversion | 0 |

All 563627 natural keys remained unique after conversion
to Python datetime microsecond precision.

## Data Quality Rules

| Condition | Records | Proposed action |
|---|---:|---|
| Null measurement | 3393 | Reject |
| Negative measurement | 3425 | Reject |
| Non-finite measurement | 0 | Reject |
| Zero weight | 5627 | Reject |
| Zero milk production | 1391 | Accept |
| Positive finite measurement | 549791 | Accept |

### Expected Ingestion Results

| Classification | Records | Percentage |
|---|---:|---:|
| Accepted | 551182 | 97.79% |
| Rejected | 12445 | 2.21% |
| Total | 563627 | 100% |

These figures reflect the proposed measurement validation
rules and the source dataset analysis, not an executed
ingestion process.

### Validation Assumptions

- Negative and null measurements are considered invalid.
- NaN and infinite measurements are rejected.
- A cow cannot have a body weight of zero.
- Zero milk production is a valid observation.
- Invalid values are not replaced through imputation.
- Invalid records will be reported during ingestion.
- Sensor units must be either kg or L.

## Validation Responsibilities

### Database Layer

- Primary key uniqueness
- Foreign key integrity
- Required fields
- Measurement idempotency
- Non-negative finite measurements
- Supported sensor units
- Non-empty cow names

### Schema and Service Layers

- Runtime payload validation
- UUID and timestamp validation
- Sensor-specific measurement validation
- Duplicate ingestion handling
- Conflict detection
- Business rule enforcement

## Scalability Considerations

The current relational model supports the assignment
dataset without requiring distributed storage.

Future improvements may include:

- Farm-level tenant isolation
- Time-based measurement partitioning
- Automated data retention policies
- Read replicas for reporting workloads
- Index optimization based on query execution plans
- Database connection pooling through PgBouncer

These improvements should be introduced based on
observed workload requirements.
