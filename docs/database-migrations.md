# Database Migrations

## Overview

Database schema changes are managed exclusively through
Alembic, using SQLAlchemy metadata as the source of truth
for schema definitions.

Migrations run in a dedicated container, independently
from the API application.

## Architecture

The Docker Compose startup sequence is:

1. PostgreSQL starts and becomes healthy.
2. The migration container executes alembic upgrade head.
3. The migration container exits successfully.
4. The API container starts.

This prevents API startup before successful schema
migration during Docker Compose orchestration.

## Initial Migration

Revision: 5f7310c90af4

The initial migration creates:

- cows
- sensors
- measurements
- Primary and foreign keys
- Check constraints
- Unique constraints
- Reporting indexes

Alembic maintains schema version information in the
alembic_version table.

## Security

The migration container uses:

- Non-root execution
- Read-only root filesystem
- Dropped Linux capabilities
- No-new-privileges
- Isolated runtime dependencies
- Environment-based database configuration
- Masked database credentials
- Internal Docker networking

PostgreSQL is not exposed directly to the host.

## Migration Connection Management

Migrations use a dedicated SQLAlchemy engine with
NullPool instead of the API connection pool.

The engine is disposed after migration execution.

## Migration Commands

Build the migration container:

    docker compose build migrations

Apply pending migrations:

    docker compose run --rm migrations

Check the current revision:

    docker compose run --rm migrations python -m alembic current

Review migration history:

    uv run --locked --all-extras alembic history

Generate SQL without applying changes:

    uv run --locked --all-extras alembic upgrade head --sql

Detect schema drift:

    docker compose run --rm migrations python -m alembic check

## Creating New Migrations

Update the SQLAlchemy models first.

Generate a migration using the dedicated container:

    docker compose run --rm \
      --volume "$PWD/migrations:/app/migrations:rw" \
      migrations \
      python -m alembic revision --autogenerate -m "description"

Review generated operations before applying the migration.

Validate code quality:

    uv run --locked --all-extras ruff check . --fix
    make format
    make check

Rebuild the migration image before applying new revisions.

## Rollback Strategy

Alembic migrations provide upgrade and downgrade functions.

Downgrades must be reviewed carefully because they may
remove tables, columns or existing data.

Test downgrade operations against isolated databases.

Production rollbacks require appropriate backups and
a reviewed recovery plan.

## Database Integrity Validation

The following command validates database constraints:

    docker compose exec -T api python - < scripts/validate_database.py

The validation covers:

- Valid entity insertion
- Database-generated identities
- Server-generated timestamps
- Duplicate measurement rejection
- Foreign key enforcement
- Invalid measurement rejection
- Invalid sensor unit rejection
- Empty cow name rejection
- Restricted entity deletion
- Transaction recovery through savepoints

Test records are rolled back after validation.

## Persistence Validation

Database persistence was validated by:

1. Inserting and committing a test record.
2. Removing the Docker Compose containers.
3. Preserving the PostgreSQL named volume.
4. Recreating the containers.
5. Retrieving the previously committed record.
6. Removing the temporary test record.
7. Confirming the database migration revision.
8. Checking for schema drift.

The PostgreSQL volume is smart-farm_postgres_data.

Never remove the database volume unless permanent
data deletion is explicitly intended.

## Continuous Integration

The infrastructure integration job validates:

- Successful migration execution
- Current database revision against migration heads
- Schema drift detection
- Database integrity constraints
- SQLAlchemy connectivity
- Connection pool lifecycle
- Container runtime security

Migration files and validation scripts are also checked
by Ruff and Mypy.

## Future Production Considerations

- Dedicated database roles for migrations and application access
- Database backups and recovery procedures
- Backward-compatible schema migrations
- Migration execution through Kubernetes Jobs
- Deployment coordination and migration locking

