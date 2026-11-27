# Reporting Architecture and Business Rules

## Overview

Sprint 3 introduces analytical processing and reporting
using the historical measurements stored in PostgreSQL.

The reporting platform provides:

- Daily recorded milk production per cow.
- Latest valid weight per cow.
- Rolling 30-day average weight.
- Potential cow health indicators.
- Data quality indicators.
- Historical reports.
- Farm-level summaries.
- Web dashboard.
- Manual and scheduled report generation.

## Architecture

Analytical processing follows the existing layered
application architecture.

### Repository Layer

Responsible for:

- PostgreSQL analytical queries.
- SQLAlchemy query construction.
- Database-side aggregations.
- Historical date filtering.
- Efficient retrieval of analytical results.

### Service Layer

Responsible for:

- Business rules.
- Consolidation of analytical results.
- Health indicator evaluation.
- Data quality evaluation.
- Report generation.

### Schema Layer

Responsible for:

- Typed reporting contracts.
- Response validation.
- JSON serialization.

### Presentation Layer

Responsible for:

- REST API responses.
- Jinja2 dashboard rendering.
- Human-readable reports.
- Manual report execution.

No additional database or processing infrastructure
is required for the initial implementation.

## Historical Dataset

| Metric | Value |
|---|---:|
| Registered cows | 128 |
| Registered sensors | 200 |
| Valid measurements | 551182 |
| Milk measurements | 297206 |
| Weight measurements | 253976 |

Historical coverage:

- Start: 2020-07-11T10:00:00Z
- End: 2024-07-11T10:00:00Z

The first and last historical dates contain partial
temporal coverage.

## Temporal Rules

All reporting calculations use UTC.

Each report is associated with a reference date.

Daily intervals use half-open boundaries:

    [reference_date 00:00 UTC, next_day 00:00 UTC)

Historical calculations must not use measurements
recorded after the selected reporting date.

Filtering is based on measured_at rather than
ingested_at.

## Daily Milk Production

Daily recorded milk production is calculated as the
sum of all valid milk measurements associated with
a cow during the selected reporting date.

Only sensors with unit L are included.

The calculation assumes that each milk measurement
represents an individual production quantity rather
than a cumulative counter.

Valid zero milk measurements are included.

No measurements must produce a null result rather
than zero.

The report also exposes:

- Milk measurement count.
- Average milk volume per measurement.

Recorded production may underestimate actual
production when measurements are missing.

## Latest Weight

Latest weight is the most recent valid weight
measurement before the exclusive end of the
reporting date.

Only sensors with unit kg are included.

Results are ordered by:

    measured_at DESC, id DESC

The measurement identifier provides deterministic
ordering when timestamps are equal.

The report includes the measurement timestamp.

No available weight measurement produces null.

Historical weight measurements may be returned when
no weight was recorded on the reporting date.

## Rolling 30-Day Average Weight

The rolling weight average uses 30 calendar days,
including the selected reporting date.

The interval is:

    [reference_date - 29 days, reference_date + 1 day)

All boundaries are calculated at midnight UTC.

The average is calculated across individual valid
weight measurements.

It is not an average of daily averages.

The report also includes:

- Weight measurement count.
- Number of distinct days with weight measurements.

Partial historical coverage is allowed.

An empty measurement interval produces null.

## Observed Measurement Frequency

| Metric | Milk | Weight |
|---|---:|---:|
| Cow-day combinations | 93004 | 91405 |
| Minimum daily measurements | 1 | 1 |
| Maximum daily measurements | 6 | 6 |
| Average daily measurements | 3.20 | 2.78 |

Measurement frequency varies across cows and dates.

Daily production reductions may therefore result from
missing measurements rather than actual reductions
in milk production.

## Health Indicators

Health indicators are configurable heuristics.

They identify potentially abnormal measurements
and are not veterinary diagnoses.

### Weight Loss

Identifier:

    weight_loss

Default threshold:

    5 percent

Calculation:

    (average_weight_30d - latest_weight)
        / average_weight_30d * 100

An alert is generated when the reduction is greater
than or equal to the configured threshold.

Minimum requirements:

- Latest valid weight available.
- Positive historical average.
- At least seven distinct days with weight measurements
  in the 30-day reference period.
- Latest weight must fall within that period.

Otherwise, the result is insufficient_data.

### Milk Production Drop

Identifier:

    milk_production_drop

Default threshold:

    20 percent

The baseline is the average of daily mean milk
measurement values during the seven calendar days
preceding the reporting date.

Days without milk measurements are excluded.

The current daily mean is calculated as:

    daily_milk_liters / milk_measurement_count

The relative reduction is calculated as:

    (baseline_mean - current_mean)
        / baseline_mean * 100

Minimum requirements:

- Current milk measurements available.
- At least five historical days with milk measurements.
- Positive historical baseline.

Otherwise, the result is insufficient_data.

Valid zero milk measurements remain part of the
calculation.

This indicator measures recorded volume per
measurement, not total biological daily production.

## Data Quality Indicators

### Milk Measurement Coverage Drop

Identifier:

    milk_measurement_coverage_drop

Default threshold:

    30 percent

Compare the current daily milk measurement count
against the average daily measurement count over
the seven preceding calendar days.

Historical days without measurements are excluded.

At least five historical days with measurements
are required.

A current measurement count of zero is permitted
for this calculation.

A reduction greater than or equal to the threshold
generates a data quality warning.

This warning must not be classified as a health alert.

## Indicator Classification

Individual indicators support the following states:

- alert
- no_alert
- insufficient_data

Overall health status:

- alert: at least one health indicator raises an alert.
- insufficient_data: no alerts, but at least one health
  indicator cannot be evaluated.
- no_alert: all health indicators were evaluated
  without generating an alert.

Data quality warnings are reported separately.

## Missing Data

| Situation | Result |
|---|---|
| No daily milk measurements | null |
| Recorded zero milk production | 0.0 |
| No historical weight | null |
| No weight in the 30-day window | null |
| Partial weight coverage | Available measurement average |
| Insufficient health history | insufficient_data |

Missing values must not be imputed automatically.

## Reporting API

Planned endpoint:

    GET /reports/daily?date=2024-07-10

The response includes:

- Reference date.
- Reporting timezone.
- Farm-level summary.
- Individual cow metrics.
- Health indicators.
- Data quality indicators.
- Measurement coverage counts.

The dashboard and report CLI must reuse the same
reporting service to avoid duplicated business logic.

## Cow Population

Reports include registered cows whose birthdate
is on or before the reporting date.

Cows without measurements are included with explicit
missing data indicators.

Historical herd membership cannot be reconstructed
because registration and departure history are not
available.

## Farm-Level Aggregations

The consolidated report includes:

- Number of eligible cows.
- Total recorded milk production.
- Average latest weight across cows with weight data.
- Number of cows with milk data.
- Number of cows with weight data.
- Number of cows with health alerts.
- Number of cows with data quality warnings.

Missing values are excluded from numeric aggregations.

If no cow has the required data, the corresponding
numeric aggregation is null.

## Performance Strategy

- Execute aggregations directly in PostgreSQL.
- Filter timestamps using explicit UTC boundaries.
- Avoid loading raw measurement history into Python.
- Avoid one analytical query per cow.
- Reuse existing database indexes initially.
- Analyze execution plans before introducing indexes.
- Evaluate materialized views only when justified.

## Validation Strategy

Unit and integration tests must cover:

- UTC date boundaries.
- Historical date isolation.
- Daily milk aggregation.
- Valid zero milk production.
- Missing measurements.
- Deterministic latest weight selection.
- Rolling 30-day weight calculations.
- Partial historical coverage.
- Health indicator thresholds.
- Insufficient historical data.
- Data quality indicators.
- Consolidated report consistency.

Analytical results must also be compared against
independent SQL queries using the full dataset.

## Limitations

- Sensor measurement completeness is not guaranteed.
- Recorded milk production may differ from actual
  production when measurements are missing.
- Weight averages are measurement-weighted.
- Historical dataset boundaries contain partial days.
- Health thresholds are configurable assumptions.
- Health indicators do not provide veterinary diagnoses.
- Historical herd membership is unavailable.
- Event-time reporting does not reconstruct the exact
  information available at a historical ingestion time.

## Implementation Roadmap

| Issue | Component |
|---|---|
| 62 | Reporting architecture and business rules |
| 63 | Daily milk production |
| 64 | Latest cow weight |
| 65 | Rolling 30-day weight average |
| 66 | Health and data quality indicators |
| 67 | Consolidated reporting service |
| 68 | Reporting API |
| 69 | Reporting dashboard |
| 70 | Report generation and scheduling |
| 71 | Integration tests and performance validation |
