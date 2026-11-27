# Container Optimization and Security

## Overview

The Smart Farm Data Platform adopts a multi-stage,
multi-target container build strategy focused on:

- Minimal runtime dependencies
- Reduced container image size
- Reduced attack surface
- Non-root execution
- Runtime security hardening
- Reproducible dependency management
- Vulnerability scanning
- Software supply chain transparency

## Container Architecture

A single Dockerfile provides two application deployment targets:

| Target | Responsibility |
|---|---|
| api | REST API, data persistence and reporting |
| migrations | Database schema version management |

Python dependencies are isolated using optional dependencies
(extras) defined in pyproject.toml and managed by UV.

All components share a single uv.lock file.

Development dependencies are excluded from runtime images.

## Base Image Strategy

Two container image configurations are supported.

### Default: Python Slim Trixie

- Builder: python:3.12-slim-trixie
- Runtime: python:3.12-slim-trixie
- Publicly accessible
- No additional registry authentication required
- Debian-based runtime with glibc compatibility

This is the default configuration to simplify local
development and assignment evaluation.

### Optional: Docker Hardened Images

- Builder: dhi.io/python:3.12-dev
- Runtime: dhi.io/python:3.12
- Reduced operating system package inventory
- Non-root runtime
- Shell-free runtime
- Requires registry authentication

Builder and runtime images must belong to the same
compatible image family.

## Base Image Evaluation

The following alternatives were evaluated:

| Base image | Size | HIGH | CRITICAL |
|---|---:|---:|---:|
| Python Slim Bookworm | N/A | 100 | 2 |
| Python Slim Trixie | 205 MB | 54 | 0 |
| Python Alpine | 79.5 MB | 16 | 0 |
| Chainguard Python | 106 MB | 0 | 0 |
| Docker Hardened Python | 119 MB | 22 | 0 |

Alpine was not selected due to potential compatibility
complexity involving musl and native Python dependencies.

Chainguard was evaluated but the publicly accessible
version did not match the project's Python 3.12 requirement.

Docker Hardened Images provided a compatible minimal
runtime while preserving Python 3.12 and glibc support.

## Optimization Results

Benchmark date: 2026-11-25

Platform: Linux ARM64, Docker Desktop.

| Image | Size | HIGH | CRITICAL |
|---|---:|---:|---:|
| Original API | 554 MB | 100 | 2 |
| Optimized API Bookworm | 297 MB | 100 | 2 |
| Optimized API Trixie | 289 MB | 54 | 0 |
| Optimized API DHI | 206 MB | 22 | 0 |
| Migrations Trixie | 282 MB | 54 | 0 |
| Migrations DHI | 198 MB | 22 | 0 |

The optimized DHI API achieved:

- 62.8% reduction in reported container image size
- 78.4% reduction in reported HIGH and CRITICAL findings
- Zero reported CRITICAL vulnerabilities
- Removal of unnecessary runtime dependencies

Image sizes are reported by Docker and should be compared
using the same platform and measurement method.

Vulnerability findings represent a point-in-time scan.
They do not guarantee the absence of exploitable
vulnerabilities.

## Runtime Security Controls

All application image targets use UID and GID 65532.

The API container additionally enforces:

- Read-only root filesystem
- All Linux capabilities dropped
- No-new-privileges enabled
- Restricted temporary filesystem using tmpfs
- Localhost-only published API port
- Private container network
- Health checks without shell dependencies

The runtime security configuration was validated through
container inspection and process-level checks.

Observed process security attributes:

    CapEff:     0000000000000000
    CapBnd:     0000000000000000
    NoNewPrivs: 1

PostgreSQL connectivity and API health were successfully
validated after applying these restrictions.

Equivalent runtime restrictions are configured for the
migration service in Docker Compose.

## Vulnerability Management

Trivy is used to identify known vulnerabilities in
operating system packages and application dependencies.

Example:

    trivy image \
      --scanners vuln \
      --severity HIGH,CRITICAL \
      smart-farm-api:latest

Remaining HIGH severity findings require ongoing review.

The original PostgreSQL image was also scanned.
Its remediation is not covered by this application
image optimization.

Base images should be rebuilt and rescanned regularly.

## Software Bill of Materials

CycloneDX SBOMs were successfully generated for all six
application image variants using Trivy.

Example:

    trivy image \
      --format cyclonedx \
      --output api.cdx.json \
      smart-farm-api:latest

Generated SBOM files are not committed to the repository.

The CI pipeline publishes SBOMs and vulnerability
reports as build artifacts.

## Running the Default Configuration

    docker compose up -d --build --wait

## Running the Hardened Configuration

    docker login dhi.io

    PYTHON_BUILDER_IMAGE=dhi.io/python:3.12-dev \
    PYTHON_RUNTIME_IMAGE=dhi.io/python:3.12 \
    docker compose up -d --build --wait

## Future Improvements

- Base image digest pinning and automated updates
- Container image signing and provenance verification
- Vulnerability remediation and exception policies
- PostgreSQL image security review
- Multi-architecture build validation
- Kubernetes securityContext enforcement
- Network policies and workload isolation


## Standalone Sensor Simulator

The sensor simulator runs as an independent Python application.

It is no longer built or deployed as a Docker container.

See [Simulator Architecture](simulator-architecture.md).

## Final Security Review

See [Final Security Review](final-security-review.md) for updated scans, alternative PostgreSQL image evaluation and residual risk assessment.
