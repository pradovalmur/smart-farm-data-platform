# Final Security Review

## Review Environment

- Review date: 2026-11-27
- Scanner: Trivy 0.76.2
- Vulnerability database refreshed before scanning
- Container platform: Linux ARM64
- Application images rebuilt using updated base images

## Vulnerability Scan Results

| Image | HIGH | CRITICAL |
|---|---:|---:|
| smart-farm-api | 54 | 0 |
| smart-farm-migrations | 54 | 0 |
| postgres:16-alpine | 32 | 1 |

## PostgreSQL Alternative Image Evaluation

| Image | HIGH | CRITICAL |
|---|---:|---:|
| postgres:16-alpine | 32 | 1 |
| postgres:16-trixie | 99 | 2 |
| postgres:16-bookworm | 141 | 4 |

The Alpine variant was retained because it presented
the lowest number of reported findings and preserves
the existing validated deployment.

Vulnerability counts alone do not establish exploitability
or overall security risk.

## Critical Vulnerability Assessment

- Identifier: CVE-2025-68121
- Component: /usr/local/bin/gosu
- Affected package: Go standard library
- Installed version: 1.24.6
- Fixed versions: 1.24.13 and 1.25.7
- Severity: CRITICAL
- Category: TLS certificate validation

The finding affects the Go standard library embedded
in the gosu executable rather than the PostgreSQL
database engine directly.

Gosu is used for process privilege switching.

The vulnerable TLS functionality is not expected to
be exercised during normal gosu execution.

This assessment is based on the component's intended
purpose. Code-level reachability was not independently
verified.

The vulnerability remains unresolved in the tested images.

## Risk Treatment

For the isolated assignment evaluation environment,
retaining the official PostgreSQL Alpine image is proposed.

Compensating controls include:

- PostgreSQL is not published to the host network.
- The API is bound to the localhost interface.
- Database access is restricted to the application network.
- Application containers run without root privileges.
- Application capabilities are dropped.
- Application root filesystems are read-only.
- No-new-privileges is enabled.

These controls reduce exposure but do not remediate
the vulnerable component.

No vulnerability suppression rules were introduced.

Production deployment requires additional vulnerability
assessment, remediation and formal risk acceptance.

## Software Supply Chain

- Locked Python dependencies.
- Independent simulator dependency lockfile.
- Automated dependency update monitoring.
- Container vulnerability scanning in CI.
- CycloneDX SBOM generation.
- Multi-stage container builds.
- Development dependencies excluded from runtime images.

SBOMs were generated for the API, migration and
PostgreSQL images.

## Repository Hygiene

The tracked-file review identified only the two
expected environment configuration templates.

No private key, actual environment configuration,
Parquet dataset or assignment PDF was identified
by the tracked-filename filter.

This review does not constitute a complete secret
scan of repository contents or Git history.

## Production Security Requirements

Before production deployment:

- Resolve or formally assess remaining vulnerabilities.
- Introduce authentication and tenant-aware authorization.
- Enforce TLS communication.
- Use managed secrets and credential rotation.
- Introduce least-privilege database roles.
- Pin and regularly update container image digests.
- Implement image signing and provenance verification.
- Enforce Kubernetes network policies.
- Validate backup restoration and disaster recovery.
- Establish continuous vulnerability management.

## Conclusion

The application images have no reported CRITICAL
findings in the point-in-time scan.

The PostgreSQL image retains one documented CRITICAL
finding associated with its gosu executable.

The platform is intended for isolated assignment
evaluation and is not approved for production deployment.
