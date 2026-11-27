# Cow Health and Data Quality Indicators

## Overview

The reporting platform identifies potential health
anomalies and measurement coverage issues using
configurable analytical rules.

These indicators are heuristics, not veterinary diagnoses.

## Components

- core/config.py
- reporting/periods.py
- reporting/results.py
- reporting/indicators.py
- repositories/reporting.py
- services/health_indicators.py

The health indicator service is independent of
the database and operates on typed analytical results.

## Configuration

| Environment variable | Default |
|---|---:|
| WEIGHT_LOSS_THRESHOLD | 5.0 |
| MILK_PRODUCTION_DROP_THRESHOLD | 20.0 |
| MILK_COVERAGE_DROP_THRESHOLD | 30.0 |
| WEIGHT_MIN_HISTORY_DAYS | 7 |
| MILK_MIN_HISTORY_DAYS | 5 |

Thresholds are expressed as percentages.

Settings are validated using Pydantic and can be
overridden through environment variables.

Docker Compose propagates the settings through
the existing .env configuration.

## Indicator Rules

Relative reduction is calculated as:

    (baseline - current) / baseline * 100

All thresholds are inclusive.

### Weight Loss

- Compare latest weight with the rolling 30-day average.
- Default threshold: 5 percent.
- Require at least seven distinct measurement days.
- Latest weight must be within the rolling interval.
- Historical baseline must be positive.

### Milk Production Drop

- Compare current average milk volume per measurement
  with the mean of historical daily averages.
- Historical interval: previous seven calendar days.
- Exclude the reporting date from the baseline.
- Default threshold: 20 percent.
- Require at least five historical measurement days.
- Require current measurements and a positive baseline.
- Recorded zero production is valid.

### Milk Measurement Coverage Drop

- Compare current measurement count with the historical
  average daily measurement count.
- Historical interval: previous seven calendar days.
- Default threshold: 30 percent.
- Require at least five historical measurement days.
- Zero current measurements can trigger a warning.
- Missing historical days are not imputed.

## Indicator Status

Each indicator returns one of:

- alert
- no_alert
- insufficient_data

Combined health status precedence:

1. alert
2. insufficient_data
3. no_alert

Data quality warnings do not independently trigger
a combined health alert.

## Historical Milk Baseline

PostgreSQL performs two aggregation stages:

1. Daily aggregation by cow and UTC calendar date.
2. Historical aggregation by cow.

Daily means and daily measurement counts are
averaged across observed days.

A LEFT OUTER JOIN preserves eligible cows
without historical measurements.

Only one additional database query is required.

## Numerical Precision

Floating-point comparisons use a small isclose
tolerance to preserve inclusive threshold semantics.

The original SQL reference returned 33 coverage warnings
because division-based numeric calculations introduced
rounding at the exact 30 percent threshold.

Three additional cows had two current measurements
and twenty historical measurements over seven days.

Their mathematical reduction is exactly 30 percent.

An independent multiplication-based SQL comparison
avoids division rounding and validates 36 warnings.

A dedicated regression test protects this behavior.

## Historical Validation

Reference date: 2024-07-10.

| Metric | Result |
|---|---:|
| Eligible cows | 128 |
| Weight loss alerts | 3 |
| Milk production alerts | 0 |
| Combined health alerts | 3 |
| No health alerts | 123 |
| Insufficient health data | 2 |
| Data quality warnings | 36 |

### Weight Loss Alerts

| Cow | Latest weight (kg) | Average weight (kg) | Reduction |
|---|---:|---:|---:|
| Joanne #6 | 452.36 | 500.69 | 9.65% |
| Stacy #9 | 454.30 | 502.85 | 9.65% |
| Anne #4 | 472.17 | 510.59 | 7.52% |

Cow identifiers, rather than names, are used
to correlate analytical results.

## Historical Boundary Validation

| Date | Health alerts | No alerts | Insufficient data | Quality warnings |
|---|---:|---:|---:|---:|
| 1900-01-01 | 0 | 0 | 0 | 0 |
| 2020-07-10 | 0 | 0 | 60 | 0 |
| 2020-07-11 | 0 | 0 | 60 | 0 |
| 2020-07-20 | 0 | 1 | 60 | 0 |
| 2022-07-10 | 0 | 60 | 68 | 13 |
| 2024-07-10 | 3 | 123 | 2 | 36 |
| 2024-07-11 | 5 | 100 | 23 | 111 |
| 2024-07-12 | 3 | 0 | 125 | 128 |
| 2024-08-10 | 0 | 0 | 128 | 0 |

All historical validation assertions passed.

## Performance

Dataset size: 551182 persisted measurements.

| Query | PostgreSQL execution time |
|---|---:|
| Daily milk production | 0.683 ms |
| Latest cow weight | 1.984 ms |
| Rolling average weight | 9.736 ms |
| Historical milk baseline | 2.362 ms |

Combined application processing:

- Four analytical queries.
- Health and data quality evaluation for 128 cows.
- Observed processing duration: 32.50 ms.

Historical milk baseline execution plan:

| Metric | Result |
|---|---:|
| Planning time | 1.306 ms |
| Execution time | 2.362 ms |
| Milk measurements aggregated | 2915 |
| Daily cow aggregates | 883 |
| Shared buffer hits | 327 |
| Daily aggregation memory | 297 kB |
| Historical aggregation memory | 96 kB |

The existing ix_measurements_timestamp index
was used successfully.

No additional indexes were required for the
tested workload.

## Automated Tests

| Metric | Result |
|---|---:|
| Application unit tests | 291 |
| Health indicator tests | 48 |
| Reporting settings tests | 13 |
| Reporting repository tests | 23 |
| Reporting period tests | 17 |
| Covered statements | 585 |
| Covered branches | 42 |
| Statement coverage | 100% |
| Branch coverage | 100% |

Ruff formatting, linting and Mypy passed.

## Limitations

- Indicators do not constitute veterinary diagnoses.
- Partial reporting days can increase coverage warnings.
- Historical sensor availability affects indicator eligibility.
- Missing measurements are not imputed.
- Cow names are not guaranteed to be unique.
- Performance measurements represent individual local
  executions with cached database pages.
- Production-scale benchmarking remains necessary.

## Conclusion

Configurable health and data quality indicators
were implemented using the existing analytical
reporting architecture.

No additional dependencies, database migrations
or infrastructure changes were required.
