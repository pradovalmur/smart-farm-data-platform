"""Validate application persistence across container recreation."""

import subprocess
from uuid import uuid4

import httpx

BASE_URL = "http://127.0.0.1:8000"


def check(condition: bool, description: str) -> None:
    """Validate an end-to-end test condition."""
    if not condition:
        raise RuntimeError(f"Validation failed: {description}")

    print(f"[OK] {description}", flush=True)


def compose(*args: str) -> None:
    """Execute a Docker Compose command."""
    subprocess.run(  # noqa: S603
        ["docker", "compose", *args],  # noqa: S607
        check=True,
        timeout=180,
    )


def main() -> None:
    """Validate persistence across container recreation."""
    cow_id = uuid4()
    weight_sensor_id = uuid4()
    milk_sensor_id = uuid4()

    cow_path = f"/cows/{cow_id}"
    weight_path = f"/sensors/{weight_sensor_id}"
    milk_path = f"/sensors/{milk_sensor_id}"

    cow_payload = {
        "name": "Persistence Integration Test Cow",
        "birthdate": "2020-01-01",
    }

    weight_payload = {
        "cow_id": str(cow_id),
        "sensor_id": str(weight_sensor_id),
        "measured_at": "2024-07-10T10:00:00Z",
        "value": 450.5,
    }

    milk_payload = {
        "cow_id": str(cow_id),
        "sensor_id": str(milk_sensor_id),
        "measured_at": "2024-07-10T11:00:00Z",
        "value": 12.5,
    }

    try:
        with httpx.Client(
            base_url=BASE_URL,
            timeout=40,
        ) as client:
            response = client.get("/health/ready")
            check(response.status_code == 200, "Application ready")

            response = client.post(cow_path, json=cow_payload)
            check(response.status_code == 201, "Cow registered")

            response = client.post(
                weight_path,
                json={"unit": "kg"},
            )
            check(response.status_code == 201, "Weight sensor registered")

            response = client.post(
                milk_path,
                json={"unit": "L"},
            )
            check(response.status_code == 201, "Milk sensor registered")

            response = client.post(
                "/measurements",
                json=weight_payload,
            )
            check(response.status_code == 201, "Weight measurement registered")
            original_weight = response.json()

            response = client.post(
                "/measurements",
                json=milk_payload,
            )
            check(response.status_code == 201, "Milk measurement registered")
            original_milk = response.json()

            response = client.get(cow_path)
            check(response.status_code == 200, "Cow retrieved")
            original_cow = response.json()

        print("[INFO] Removing containers while preserving volumes", flush=True)

        compose("down")

        print("[INFO] Recreating application containers", flush=True)

        compose(
            "up",
            "-d",
            "--wait",
            "--wait-timeout",
            "120",
        )

        with httpx.Client(
            base_url=BASE_URL,
            timeout=40,
        ) as client:
            response = client.get("/health/live")
            check(response.status_code == 200, "Liveness after recreation")

            response = client.get("/health/ready")
            check(response.status_code == 200, "Readiness after recreation")

            response = client.get(cow_path)
            check(response.status_code == 200, "Cow persisted")
            check(
                response.json() == original_cow,
                "Cow and latest measurement unchanged",
            )

            response = client.get(weight_path)
            check(response.status_code == 200, "Weight sensor persisted")
            check(
                response.json()["unit"] == "kg",
                "Weight sensor unit preserved",
            )

            response = client.get(milk_path)
            check(response.status_code == 200, "Milk sensor persisted")
            check(
                response.json()["unit"] == "L",
                "Milk sensor unit preserved",
            )

            response = client.post(cow_path, json=cow_payload)
            check(response.status_code == 200, "Cow remains idempotent")

            response = client.post(
                weight_path,
                json={"unit": "kg"},
            )
            check(response.status_code == 200, "Weight sensor remains idempotent")

            response = client.post(
                milk_path,
                json={"unit": "L"},
            )
            check(response.status_code == 200, "Milk sensor remains idempotent")

            response = client.post(
                "/measurements",
                json=weight_payload,
            )

            check(
                response.status_code == 200,
                "Weight measurement remains idempotent",
            )

            check(
                response.json() == original_weight,
                "Original weight measurement unchanged",
            )

            response = client.post(
                "/measurements",
                json=milk_payload,
            )

            check(
                response.status_code == 200,
                "Milk measurement remains idempotent",
            )

            check(
                response.json() == original_milk,
                "Original milk measurement unchanged",
            )

            response = client.post(
                "/measurements",
                json={**weight_payload, "value": 999.0},
            )

            check(
                response.status_code == 409,
                "Conflicting measurement rejected after recreation",
            )

            response = client.get(cow_path)

            check(
                response.json() == original_cow,
                "Original data preserved after conflicting request",
            )

    finally:
        print("[INFO] Ensuring infrastructure is running", flush=True)

        compose("up", "-d", "--wait", "--wait-timeout", "120")

        cleanup_code = """
import sys
from uuid import UUID

from sqlalchemy import delete, func, select

from smart_farm.database.session import get_session_factory
from smart_farm.models import Cow, Measurement, Sensor

cow_id = UUID(sys.argv[1])
sensor_ids = [UUID(value) for value in sys.argv[2:]]

with get_session_factory()() as session:
    count = session.scalar(
        select(func.count())
        .select_from(Measurement)
        .where(Measurement.cow_id == cow_id)
    )

    print(f"Persisted test measurements: {count}")

    session.execute(
        delete(Measurement).where(
            Measurement.cow_id == cow_id,
            Measurement.sensor_id.in_(sensor_ids),
        )
    )

    session.execute(
        delete(Sensor).where(Sensor.id.in_(sensor_ids))
    )

    session.execute(
        delete(Cow).where(Cow.id == cow_id)
    )

    session.commit()
"""

        compose(
            "exec",
            "-T",
            "api",
            "python",
            "-c",
            cleanup_code,
            str(cow_id),
            str(weight_sensor_id),
            str(milk_sensor_id),
        )

        print("[OK] Integration test records removed")

    print("[OK] Persistence integration validation completed")


if __name__ == "__main__":
    main()
