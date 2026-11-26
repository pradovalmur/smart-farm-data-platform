#!/usr/bin/env bash

set -euo pipefail

BASE_URL="http://localhost:8000"

check_status() {
    local endpoint="$1"
    local expected="$2"
    local actual

    actual=$(curl --silent --show-error \
        --max-time 40 \
        --output /dev/null \
        --write-out "%{http_code}" \
        "${BASE_URL}${endpoint}")

    if [[ "$actual" != "$expected" ]]; then
        echo "[ERROR] ${endpoint}: expected ${expected}, got ${actual}"
        exit 1
    fi

    echo "[OK] ${endpoint} returned HTTP ${actual}"
}

restore_database() {
    echo "[INFO] Ensuring PostgreSQL is running"
    docker compose start postgres
}

trap restore_database EXIT

echo "[INFO] Validating healthy application"

check_status "/health/live" 200
check_status "/health/ready" 200

echo "[INFO] Stopping PostgreSQL"

docker compose stop postgres

check_status "/health/live" 200
check_status "/health/ready" 503

echo "[INFO] Restoring PostgreSQL"

docker compose start postgres

echo "[INFO] Waiting for application readiness"

recovered=false

for attempt in $(seq 1 30); do
    status=$(curl --silent --show-error \
        --max-time 10 \
        --output /dev/null \
        --write-out "%{http_code}" \
        "${BASE_URL}/health/ready" || true)

    if [[ "$status" == "200" ]]; then
        recovered=true
        break
    fi

    echo "[INFO] Waiting for recovery: attempt ${attempt}/30"

    sleep 2
done

if [[ "$recovered" != "true" ]]; then
    echo "[ERROR] Application readiness did not recover"
    exit 1
fi

check_status "/health/live" 200
check_status "/health/ready" 200

trap - EXIT

echo "[OK] Readiness integration validation completed"
