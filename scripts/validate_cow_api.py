"""Validate cow HTTP endpoints against PostgreSQL."""

import json
from datetime import UTC, datetime, timedelta
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4

from sqlalchemy import delete, func, select

from smart_farm.database.session import get_session_factory
from smart_farm.models import Cow, Measurement, Sensor
from smart_farm.schemas import MeasurementCreate, SensorCreate
from smart_farm.services import MeasurementService, SensorService

BASE_URL = "http://127.0.0.1:8000"


def check(condition: bool, description: str) -> None:
    """Validate an integration test condition."""
    if not condition:
        raise RuntimeError(f"Validation failed: {description}")

    print(f"[OK] {description}")


def request(
    method: str,
    path: str,
    payload: dict[str, object] | None = None,
) -> tuple[int, dict[str, object]]:
    """Execute an HTTP request against the running API."""
    data = json.dumps(payload).encode("utf-8") if payload is not None else None

    http_request = Request(  # noqa: S310
        url=f"{BASE_URL}{path}",
        data=data,
        headers={"Content-Type": "application/json"},
        method=method,
    )

    try:
        with urlopen(http_request, timeout=10) as response:  # noqa: S310
            body: dict[str, object] = json.loads(response.read())
            return response.status, body

    except HTTPError as exc:
        with exc:
            error_body: dict[str, object] = json.loads(exc.read())
            return exc.code, error_body


def main() -> None:
    """Validate cow API operations."""
    factory = get_session_factory()

    cow_id = uuid4()
    sensor_id = uuid4()
    path = f"/cows/{cow_id}"

    payload: dict[str, object] = {
        "name": "API Integration Test Cow",
        "birthdate": "2020-01-01",
    }

    try:
        status_code, body = request("POST", path, payload)

        check(status_code == 201, "Cow creation returns HTTP 201")
        check(body["id"] == str(cow_id), "Correct cow identifier")

        status_code, body = request("POST", path, payload)

        check(status_code == 200, "Idempotent registration returns HTTP 200")
        check(body["id"] == str(cow_id), "Existing cow returned")

        status_code, _ = request(
            "POST",
            path,
            {
                **payload,
                "name": "Conflicting Cow",
            },
        )

        check(status_code == 409, "Conflicting registration returns HTTP 409")

        status_code, body = request("GET", path)

        check(status_code == 200, "Cow retrieval returns HTTP 200")
        check(body["name"] == payload["name"], "Original cow data preserved")
        check(
            body["latest_measurement"] is None,
            "Cow without measurements returns null",
        )

        status_code, _ = request("GET", f"/cows/{uuid4()}")

        check(status_code == 404, "Unknown cow returns HTTP 404")

        status_code, _ = request(
            "POST",
            path,
            {**payload, "name": ""},
        )

        check(status_code == 422, "Invalid payload returns HTTP 422")

        status_code, _ = request("GET", "/cows/invalid-uuid")

        check(status_code == 422, "Invalid UUID returns HTTP 422")

        with factory() as session:
            count = session.scalar(
                select(func.count()).select_from(Cow).where(Cow.id == cow_id)
            )

            check(count == 1, "Exactly one cow persisted")

            SensorService(session).register(
                sensor_id,
                SensorCreate(unit="kg"),
            )

            measurements = MeasurementService(session)
            timestamp = datetime.now(UTC)

            measurements.register(
                MeasurementCreate(
                    cow_id=cow_id,
                    sensor_id=sensor_id,
                    measured_at=timestamp - timedelta(hours=1),
                    value=445.0,
                )
            )

            latest = measurements.register(
                MeasurementCreate(
                    cow_id=cow_id,
                    sensor_id=sensor_id,
                    measured_at=timestamp,
                    value=450.5,
                )
            )

            latest_id = latest.id

        status_code, body = request("GET", path)

        check(status_code == 200, "Cow with measurements returns HTTP 200")

        measurement = body["latest_measurement"]

        if not isinstance(measurement, dict):
            raise RuntimeError("Latest measurement missing")

        check(measurement["id"] == latest_id, "Latest measurement returned")
        check(measurement["value"] == 450.5, "Correct measurement value")
        check(measurement["unit"] == "kg", "Correct sensor unit")
        check(
            measurement["sensor_id"] == str(sensor_id),
            "Correct sensor identifier",
        )

    finally:
        with factory() as session:
            session.execute(
                delete(Measurement).where(
                    Measurement.cow_id == cow_id,
                    Measurement.sensor_id == sensor_id,
                )
            )

            session.execute(delete(Sensor).where(Sensor.id == sensor_id))

            session.execute(delete(Cow).where(Cow.id == cow_id))

            session.commit()

        print("[OK] Integration test records removed")

    status_code, _ = request("GET", path)

    check(status_code == 404, "Test cow successfully removed")

    print("[OK] Cow API integration validation completed")


if __name__ == "__main__":
    main()
