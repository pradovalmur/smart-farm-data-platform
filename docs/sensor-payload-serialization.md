# Sensor Payload Serialization

## Overview

The simulator serialization layer converts source Parquet
records into JSON-compatible HTTP request payloads.

It remains independent from the Smart Farm API package.

## Components

- payloads.py: TypedDict payload definitions and
  registration dataclasses.
- serializer.py: Source record conversion and
  serialization error handling.

## Supported Operations

| Function | API endpoint |
|---|---|
| serialize_cow | POST /cows/{cow_id} |
| serialize_sensor | POST /sensors/{sensor_id} |
| serialize_measurement | POST /measurements |

## Data Conversion

- UUID identifiers are normalized into canonical strings.
- Birthdates are serialized using ISO 8601.
- Unix timestamps are converted into UTC timestamps.
- Timestamp microsecond precision is preserved within
  Python datetime resolution.
- Additional source fields are ignored.
- Source records are not modified.

## Measurement Value Policy

| Source value | Serialization behavior |
|---|---|
| Positive | Preserved |
| Negative | Preserved |
| Zero | Preserved |
| Null | Preserved as JSON null |
| NaN | Serialization error |
| Infinity | Serialization error |

The simulator does not enforce measurement business rules.

Negative, zero and null values are submitted to the API
for business validation.

Non-finite values cannot be represented in standard JSON
and therefore raise serialization errors.

## Error Handling

PayloadSerializationError identifies records that cannot
be converted into supported request payloads.

Examples include:

- Missing required fields.
- Invalid UUID identifiers.
- Unsupported field types.
- Invalid timestamps.
- Non-finite numeric values.

## Real Dataset Validation

| Dataset | Serialized records |
|---|---:|
| Cows | 128 |
| Sensors | 200 |
| Measurements | 563627 |
| Total | 563955 |

Measurement distribution:

| Value category | Records |
|---|---:|
| Positive | 549791 |
| Zero | 7018 |
| Null | 3393 |
| Negative | 3425 |

All source records were successfully serialized into
standard JSON without serialization failures.

This validation did not submit records to the API.

## Automated Validation

- 43 serialization tests.
- 72 total simulator tests.
- 190 Smart Farm tests.
- 100 percent simulator statement coverage.
- 100 percent simulator branch coverage.
- Ruff and Mypy passed.

## Next Steps

The asynchronous HTTP client will consume the serialized
payloads and submit individual requests to the Smart Farm API.
