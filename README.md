# Smart Farm Data Platform

A containerized data engineering platform for collecting,
validating, storing and reporting cattle sensor measurements.

## Technology Stack

- Python 3.12
- FastAPI
- Pydantic
- PostgreSQL
- SQLAlchemy
- Alembic
- PyArrow
- HTTPX
- Docker Compose
- GitHub Actions

## Project Status

Under development.

## Standalone Sensor Simulator

The sensor simulator is an independent Python project
located in `simulator/`.

Install and validate its environment:

    make simulator-install
    make simulator-check
    make simulator-coverage

The simulator communicates with Smart Farm exclusively
through its HTTP API and does not require database access.

See [Simulator Architecture](docs/simulator-architecture.md)
and [Simulator README](simulator/README.md).
