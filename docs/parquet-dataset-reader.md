# Parquet Dataset Reader

## Overview

The standalone sensor simulator uses PyArrow to read
source Parquet datasets incrementally.

The reader is responsible for data access and structural
validation, without applying business validation rules.

## Supported Datasets

| Dataset | Records | Required columns |
|---|---:|---|
| cows.parquet | 128 | id, name, birthdate |
| sensors.parquet | 200 | id, unit |
| measurements.parquet | 563627 | sensor_id, cow_id, timestamp, value |

## Configuration

The batch size is configurable through BATCH_SIZE.

- Default: 1000
- Minimum: 1
- Maximum: 100000

Batch size is independent of HTTP ingestion concurrency.

## Reader Interface

The ParquetDatasetReader exposes three operations:

- count_rows: retrieve record counts from Parquet metadata.
- iter_batches: incrementally yield batches of records.
- iter_records: incrementally yield individual records.

Both iteration methods expose generators that can be
explicitly closed to release associated resources.

## Scalability

The reader uses PyArrow iter_batches instead of loading
the entire dataset into memory.

Column projection excludes unnecessary source columns,
including Pandas-generated index columns.

For the current measurement dataset, a batch size of
1000 produces 564 batches.

## Data Preservation

The reader preserves original source values, including:

- Null measurements.
- Negative measurements.
- Zero measurements.
- Original timestamps.
- Original identifiers.

Serialization and business validation are handled
by subsequent application layers.

## Error Handling

DatasetReadError handles missing, unreadable and
corrupted source files.

DatasetSchemaError identifies missing required columns.

Parquet resources are closed after successful execution,
read failures or explicit generator termination.

## Type Safety

Mypy strict mode is enabled.

A library-specific exception is configured for PyArrow
because its installed version does not provide typing stubs.

## Validation

- 17 dataset reader tests.
- 6 new batch configuration tests.
- 29 total simulator tests.
- 100 percent statement coverage.
- 100 percent branch coverage.
- Ruff and Mypy passed.

## Related Documentation

See [Sensor Distribution Analysis](sensor-distribution.md)
for the relationship between cows and shared sensors.
