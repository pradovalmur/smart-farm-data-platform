# Changelog

## [1.0.0] - 2026-11-27

First stable assignment release.

### Application

- REST API for cow, sensor and measurement management.
- PostgreSQL persistence and Alembic migrations.
- Runtime validation and idempotent ingestion.
- Liveness and readiness endpoints.

### Data Ingestion

- Independent Parquet sensor simulator.
- Asynchronous HTTP ingestion.
- Bounded concurrency and retry policies.
- Structured ingestion execution reports.
- Full historical dataset validation.
- Idempotent dataset replay.

### Reporting

- Daily milk production per cow.
- Latest valid cattle weight.
- Rolling 30-day average weight.
- Configurable health and data quality indicators.
- Historical reporting.
- Responsive web dashboard.
- JSON, CSV and text exports.
- Scheduler-compatible report generation.

### Infrastructure and Security

- Docker Compose deployment.
- Multi-stage container builds.
- Non-root application containers.
- Runtime security hardening.
- Automated vulnerability scanning.
- CycloneDX SBOM generation.
- Documented residual security findings.

### Quality Assurance

- 389 application unit tests.
- 393 simulator unit tests.
- 10 simulator integration tests.
- 100% measured Python statement and branch coverage.
- Database, API and reporting integration validation.
- Clean environment deployment validation.
- Automated GitHub Actions continuous integration.

### Documentation

- Assignment requirements traceability.
- Installation and execution instructions.
- Technical architecture and business rules.
- Performance benchmarks.
- Production architecture and scalability proposal.
- Final security review.

### Known Limitations

- Single-farm deployment.
- No production authentication or tenant isolation.
- External daily scheduler not activated.
- European-scale architecture not deployed or load-tested.
- Documented residual PostgreSQL image vulnerability.
- Health indicators are analytical heuristics,
  not veterinary diagnoses.
