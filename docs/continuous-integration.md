# Continuous Integration

## Overview

The project uses GitHub Actions to automatically validate
code quality, application tests, container images and
infrastructure integration.

## Pipeline Triggers

- Pull requests targeting main
- Pushes to main
- Manual workflow execution

## Pipeline Jobs

| Job | Responsibility |
|---|---|
| Code Quality | UV lock validation, Ruff and Mypy |
| Automated Tests | Pytest, coverage and test reports |
| Container API | Build, dependency isolation and security |
| Container Migrations | Build, dependency isolation and security |
| Infrastructure Integration | Docker Compose and runtime validation |

Code quality and automated tests execute in parallel.

Container builds and infrastructure integration execute
after both initial jobs succeed.

## Security Controls

- GitHub Actions pinned to full commit SHAs
- Minimum GitHub token permissions
- Checkout credentials are not persisted
- Non-root container execution
- Runtime dependency isolation
- Trivy vulnerability scanning
- CycloneDX SBOM generation
- Read-only API filesystem validation
- Linux capabilities validation
- Privilege escalation prevention

## Vulnerability Policy

HIGH severity findings are reported for review.

CRITICAL severity findings cause the pipeline to fail.

Remaining vulnerabilities must be reviewed and remediated
as fixes become available.

The default Trixie container images are used in CI to
avoid additional registry authentication requirements.

Docker Hardened Images remain an optional runtime
configuration.

## Infrastructure Integration

The pipeline starts an isolated Docker Compose environment
and validates:

- PostgreSQL health
- API health endpoint
- Database connectivity
- Non-root execution
- Read-only root filesystem
- Temporary filesystem accessibility
- Linux capabilities
- No-new-privileges enforcement

The temporary environment and its volumes are removed
after execution.

## Build Artifacts

Artifacts are retained for seven days.

| Artifact | Contents |
|---|---|
| test-reports | Pytest JUnit and coverage XML |
| security-api | Vulnerability report and SBOM |
| security-migrations | Vulnerability report and SBOM |
| infrastructure-reports | Docker Compose logs and status |

## Dependency Management

Dependabot is configured to check for weekly updates to:

- UV dependencies
- GitHub Actions
- Docker images

Dependency updates must pass the CI pipeline before merge.

## Branch Management

Development follows an issue-based workflow using feature
branches and pull requests.

The current private repository plan does not support the
desired branch protection configuration.

Successful CI execution must therefore be verified manually
before merging pull requests.

## Local Validation

    make check
    uv lock --check
    actionlint .github/workflows/ci.yml

## Future Improvements

- Minimum test coverage enforcement
- Database integration tests
- End-to-end ingestion tests
- Automated container image publishing
- Container signing and provenance verification
- Multi-architecture container builds
- Automated deployment workflows
- Required status checks and branch protection


## Standalone Simulator CI

The Simulator Quality and Tests job independently validates
the simulator project located in `simulator/`.

It executes dependency isolation checks, Ruff, Mypy,
unit tests and coverage reporting.

The `simulator-test-reports` artifact contains the JUnit
and coverage reports.

Container builds and security scans apply only to the API
and migrations images.
