# Sensor Distribution Analysis

## Dataset Summary

- Total cows: 128
- Total sensors: 200
- Milk sensors: 106
- Weight sensors: 94
- Total measurements: 563627

## Findings

- All 200 sensors are shared across multiple cows.
- Each sensor has recorded measurements for 123 to 128 cows.
- 112 cows have measurements from all 200 sensors.
- All 128 cows have valid weight and milk measurements.
- No unused sensors were identified.
- No cows without measurements were identified.

## Architecture Implications

Sensors are not exclusively assigned to individual cows.

The relationship between cows and sensors is many-to-many,
represented through the measurements table.

The existing database model supports this relationship
without requiring schema changes.

## Reporting Implications

Reports must aggregate measurements by cow, measurement
type and event timestamp, independently of sensor identity.

Missing measurements must not be interpreted as zero values.

Complete historical coverage does not guarantee complete
daily coverage.
