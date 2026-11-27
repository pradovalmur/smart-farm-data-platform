# Reporting Dashboard

## Overview

The Smart Farm dashboard provides a responsive web interface
for daily herd analytics and health monitoring.

It uses server-side rendering with FastAPI and Jinja2,
CSS and native JavaScript.

No external frontend framework, CDN or additional
container is required.

## Access

    http://localhost:8000/dashboard

Historical reporting example:

    http://localhost:8000/dashboard\?date\=2024-07-10

The default reporting date is the previous UTC day.

## Architecture

Components:

- api/routers/dashboard.py
- api/templates/dashboard.html
- api/static/dashboard.css
- api/static/dashboard.js
- api/main.py

The dashboard reuses the existing reporting endpoint
handler, preserving:

- Reporting date validation.
- Consolidated analytical processing.
- Read-only repeatable read transactions.
- Database availability error handling.
- Typed reporting response models.

No analytical business logic is duplicated.

## Features

### Herd KPIs

- Eligible cows.
- Daily milk production.
- Average latest weight.
- Health alerts.
- Data quality warnings.
- Insufficient health data.

### Visual Analytics

- Herd health distribution chart.
- Measurement availability progress bars.
- Dedicated health alerts table.

### Individual Cow Reports

- Daily milk production.
- Milk measurement count.
- Latest recorded weight.
- Rolling 30-day average weight.
- Health status.
- Data quality status.
- Expandable indicator details.
- Historical measurement coverage.

### Interactive Controls

- Reporting date selection.
- Search by cow name or UUID.
- Health status filtering.
- Data quality filtering.
- Alphabetical sorting.
- Milk production sorting.
- Latest weight sorting.
- Weight reduction sorting.

Search, filtering and sorting are performed locally
in the browser without additional database queries.

## Presentation Rules

- Numerical values are displayed with two decimal places.
- Missing analytical values are displayed as N/A.
- Recorded zero values remain distinguishable from missing data.
- Health alerts and data quality warnings are displayed separately.
- Health indicators are not presented as veterinary diagnoses.
- The interface supports desktop and mobile layouts.

## Security

Jinja2 HTML autoescaping protects rendered cow names
and other dynamic template values.

An automated test validates escaping of injected script content.

JavaScript and CSS assets are served locally.

No additional database write operations are introduced.

## Runtime Validation

Reference date: 2024-07-10.

| Metric | Result |
|---|---:|
| Eligible cows | 128 |
| Cows with milk data | 126 |
| Milk production (L) | 1893.78 |
| Milk measurements | 399 |
| Average latest weight (kg) | 547.54 |
| Health alerts | 3 |
| No health alerts | 123 |
| Insufficient health data | 2 |
| Data quality warnings | 36 |

Dashboard results matched the previously validated
REST API and consolidated reporting service.

The following runtime scenarios were validated:

- Historical dashboard generation.
- Static CSS and JavaScript delivery.
- Invalid reporting date handling.
- Default reporting date.
- Search by name and UUID.
- Health and data quality filtering.
- Numerical sorting.
- Expandable individual indicator details.
- Empty search results.
- Responsive layout.

Browser interactions were manually validated.

## Automated Tests

Eight additional dashboard tests were implemented.

| Metric | Result |
|---|---:|
| Application unit tests | 342 |
| Dashboard tests | 8 |
| Covered Python statements | 786 |
| Covered Python branches | 50 |
| Python statement coverage | 100% |
| Python branch coverage | 100% |

Ruff formatting, linting and Mypy passed.

## Deployment

HTML templates and static assets are packaged with
the smart_farm Python module.

The existing API Docker image serves the dashboard.

No new dependencies, containers, infrastructure
resources or database migrations are required.

## Limitations

- Browser interactions are manually validated.
- Python coverage does not measure JavaScript coverage.
- All eligible cows are rendered in a single report.
- Large herds may require server-side pagination.
- Production authentication and authorization are not implemented.
- The default reporting date may have no recorded measurements
  when using a historical dataset.

## Conclusion

The Smart Farm dashboard provides a user-friendly
interface for consolidated herd analytics without
introducing additional infrastructure complexity.
