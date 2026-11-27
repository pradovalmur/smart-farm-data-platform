#!/usr/bin/env bash

set -euo pipefail

echo "========================================"
echo "Smart Farm Integration Test Suite"
echo "========================================"

echo "[INFO] Starting infrastructure"

docker compose up -d --build --wait --wait-timeout 120

echo "[INFO] Validating database migration revision"

docker compose run --rm migrations \
    python -m alembic current --check-heads

echo "[INFO] Validating database schema drift"

docker compose run --rm migrations \
    python -m alembic check

echo "[INFO] Validating database integrity"

docker compose exec -T api python - \
    < scripts/validate_database.py

echo "[INFO] Validating application services"

docker compose exec -T api python - \
    < scripts/validate_services.py

echo "[INFO] Validating Cow API"

docker compose exec -T api python - \
    < scripts/validate_cow_api.py

echo "[INFO] Validating Sensor API"

docker compose exec -T api python - \
    < scripts/validate_sensor_api.py

echo "[INFO] Validating Measurement API"

docker compose exec -T api python - \
    < scripts/validate_measurement_api.py

echo "[INFO] Validating reporting database and snapshot consistency"

docker compose exec -T api python - \
    < scripts/validate_reporting_database.py

echo "[INFO] Validating reporting interfaces"

docker compose exec -T api python - \
    < scripts/validate_reporting_interfaces.py

echo "[INFO] Validating persistence across container recreation"

uv run --locked --all-extras python scripts/validate_persistence.py

echo "[INFO] Validating application readiness"

bash scripts/validate_readiness.sh

echo "========================================"
echo "[OK] All integration tests passed"
echo "========================================"
