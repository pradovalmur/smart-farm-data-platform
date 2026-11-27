# Production Architecture and Scalability

## Current Architecture

The implemented platform targets a single farm using
FastAPI, PostgreSQL, a standalone sensor simulator
and a shared reporting service.

The architecture separates ingestion, validation,
persistence, analytical processing and presentation.

## Proposed European-Scale Architecture

The following architecture represents a future production
deployment rather than an implemented environment.

```mermaid
flowchart TD
    A[European Farms] --> B[API Gateway]
    B --> C[Ingestion API - Kubernetes]
    C --> D[Kafka]
    D --> E[Ingestion Consumers]
    D --> F[Object Storage Archive]
    E --> G[(PostgreSQL)]
    E --> H[Dead Letter Topic]
    G --> I[Reporting Service]
    F --> J[Historical Analytics]
    J --> I
    K[Scheduled CronJobs] --> I
    I --> L[Reporting API]
    I --> M[Dashboard]
    I --> N[Report Storage]
```

## Capacity Planning

Assume an illustrative deployment of:

- 100,000 farms.
- 100 cows per farm.
- Six measurements per cow per day.

| Metric | Estimated volume |
|---|---:|
| Cows | 10 million |
| Daily measurements | 60 million |
| Average events per second | 694 |
| Illustrative peak at 10x average | 6,944 events/s |
| Annual measurements | 21.9 billion |

These figures are hypothetical sizing assumptions,
not actual European agricultural statistics.

Production capacity must be established through
representative load testing.

## Ingestion

Introduce a durable Kafka event stream between
the ingestion API and persistence consumers.

The API validates authentication, tenant ownership
and the incoming event contract before accepting data.

Return HTTP 202 only after durable event acceptance.

Unlike the current synchronous persistence contract,
asynchronous acceptance does not imply database persistence.

Consumers provide:

- Bounded concurrency and backpressure.
- At-least-once delivery.
- Idempotent database writes.
- Retry policies and dead-letter handling.
- Consumer lag monitoring.
- Controlled event replay.

Partition events using farm and cow identifiers
to preserve ordering for each cow within a partition.

## Multi-Tenancy

Introduce a farm entity and tenant identifiers
throughout the data model.

Cow identifiers, sensor ownership, measurement
uniqueness and analytical queries must be tenant-aware.

Tenant identity must be derived from authenticated
credentials rather than trusted request parameters.

Use PostgreSQL row-level security where appropriate,
combined with application-level authorization.

Large tenants or regional workloads may require
dedicated database shards.

## Storage

### PostgreSQL

Retain PostgreSQL for operational data,
reference entities and recent analytical workloads.

Introduce:

- Time-based measurement partitioning.
- Tenant-aware indexes and constraints.
- Connection pooling.
- High availability and automated failover.
- Point-in-time recovery.
- Read replicas where consistency requirements permit.

Partitioning and indexes must be validated against
representative query plans and workload distributions.

### Object Storage

Archive historical sensor events in durable object storage.

Use partitioned Parquet datasets or an appropriate
transactional analytical table format.

Apply retention policies, encryption, lifecycle
management and periodic file compaction.

Object storage provides historical replay capability
and reduces pressure on operational databases.

## Analytical Processing

The current PostgreSQL implementation avoids
application-level N+1 analytical queries.

At larger scale, introduce incremental processing
and precomputed daily aggregates.

Possible approaches include:

- PostgreSQL incremental aggregation tables.
- Kafka and Apache Flink for event-time processing.
- Distributed analytical processing over object storage.

Select additional processing infrastructure only
when justified by workload requirements.

Handle late-arriving events using event-time windows,
controlled recomputation and report versioning.

## Scheduling

Use Kubernetes CronJobs or a dedicated workflow
orchestrator to generate daily reports.

Requirements include:

- Explicit reporting timezone.
- Previous-day processing.
- Tenant-aware execution.
- Bounded parallelism.
- Retry and timeout policies.
- Idempotent report generation.
- Durable report publication.
- Monitoring of report completeness.

The current reporting CLI provides a reusable
entry point for scheduled execution.

## Availability and Disaster Recovery

Deploy application replicas across availability zones.

Use managed or highly available Kafka and PostgreSQL
services with appropriate replication configurations.

Define and test recovery time and recovery point
objectives according to business requirements.

Validate backup restoration and disaster recovery
procedures regularly.

## Observability

Collect centralized logs, metrics and distributed traces.

Monitor:

- API request rates, errors and latency.
- Accepted and rejected measurements.
- Kafka consumer lag.
- Database connection utilization.
- Query execution latency.
- Reporting execution duration.
- Missing and delayed sensor measurements.
- Report generation failures.

Use OpenTelemetry-compatible instrumentation,
Prometheus and Grafana or managed equivalents.

## Security

Production deployment requires:

- TLS encryption.
- Authentication and tenant-aware authorization.
- API rate limiting.
- Private database connectivity.
- Least-privilege database roles.
- Managed secrets and credential rotation.
- Kubernetes network policies.
- Container image scanning and signing.
- Audit logging.
- Data retention and privacy controls.

## Infrastructure and Deployment

Use Terraform to provision cloud infrastructure.

Deploy application workloads through Kubernetes
manifests or Helm charts.

Use CI/CD pipelines for testing, image publication,
security validation and controlled deployment.

Separate development, staging and production
environments.

## Evolution Strategy

1. Preserve the current modular application.
2. Introduce production authentication and tenant isolation.
3. Scale PostgreSQL and optimize measured bottlenecks.
4. Introduce durable asynchronous ingestion.
5. Archive historical data to object storage.
6. Introduce incremental or distributed analytics.
7. Validate regional scaling and disaster recovery.

This approach avoids premature infrastructure
complexity while providing a clear evolution path.

## Limitations

The proposed distributed architecture has not been
implemented or load-tested.

The current local benchmarks demonstrate assignment
workload performance, not European-scale capacity.
