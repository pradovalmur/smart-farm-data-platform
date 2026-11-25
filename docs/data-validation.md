# Data Validation

## Overview

Incoming API data is validated using Pydantic before
reaching the service and persistence layers.

Validation schemas are independent of SQLAlchemy models
and do not require database connectivity.

## Schema Organization

- CowCreate
- CowResponse
- SensorCreate
- SensorResponse
- MeasurementCreate
- MeasurementResponse

Request schemas reject unknown fields.
Response schemas support SQLAlchemy model conversion
through from_attributes=True.

## Cow Validation

- Cow identifiers are UUIDs provided through the API path.
- Names must contain between 1 and 255 characters.
- Leading and trailing whitespace is removed.
- Empty names are rejected.
- Birthdates must be valid dates.
- Future birthdates are rejected.

## Sensor Validation

- Sensor identifiers are UUIDs provided through the API path.
- Supported units are kg and L.
- Units are case-sensitive.
- Unsupported units are rejected.

## Measurement Validation

- Cow and sensor identifiers must be valid UUIDs.
- Measurement timestamps must be timezone-aware.
- Timestamps are normalized to UTC.
- Measurement values must be numeric and finite.
- Negative values are rejected.
- Null values are rejected.
- NaN and infinity are rejected.
- Numeric strings and booleans are rejected.
- Zero values are accepted at the schema level.

## Service Layer Validation

The following rules require database access and will
be implemented in the service layer:

- Cow existence.
- Sensor existence.
- Zero weight measurements must be rejected.
- Zero milk production measurements are allowed.
- Duplicate measurement handling.
- Conflicting measurement handling.

## Invalid Data Policy

Invalid measurements are rejected rather than corrected,
silently discarded or replaced with estimated values.

This preserves data integrity and makes ingestion
failures observable.

Future measurement timestamps are not currently rejected
because a sensor clock tolerance policy has not been defined.

## Validation Layers

Pydantic validates incoming data structure and field values.

The service layer validates business rules and
relationships between entities.

PostgreSQL enforces persistence-level integrity constraints.

## Testing

The validation schemas have 48 dedicated unit tests:

- Cow schemas: 10 tests.
- Sensor schemas: 12 tests.
- Measurement schemas: 26 tests.

Tests cover valid inputs, invalid inputs, timestamp
normalization, required fields and ORM serialization.

At the completion of this task, the application has
84 passing unit tests and 100 percent code coverage.
