"""Validate sensor HTTP endpoints against PostgreSQL."""

import json
from http.client import HTTPConnection
from uuid import uuid4

from sqlalchemy import delete, func, select

from smart_farm.database.session import get_session_factory
from smart_farm.models import Sensor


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
    connection = HTTPConnection(
        "127.0.0.1",
        port=8000,
        timeout=10,
    )

    body = json.dumps(payload) if payload is not None else None

    try:
        connection.request(
            method,
            path,
            body=body,
            headers={"Content-Type": "application/json"},
        )

        response = connection.getresponse()

        result: dict[str, object] = json.loads(response.read())

        return response.status, result

    finally:
        connection.close()


def main() -> None:
    """Validate sensor registration and retrieval."""
    factory = get_session_factory()

    weight_sensor_id = uuid4()
    milk_sensor_id = uuid4()

    weight_path = f"/sensors/{weight_sensor_id}"
    milk_path = f"/sensors/{milk_sensor_id}"

    try:
        status, body = request(
            "POST",
            weight_path,
            {"unit": "kg"},
        )

        check(status == 201, "Weight sensor creation returns HTTP 201")
        check(
            body
            == {
                "id": str(weight_sensor_id),
                "unit": "kg",
            },
            "Correct weight sensor response",
        )

        status, body = request(
            "POST",
            weight_path,
            {"unit": "kg"},
        )

        check(status == 200, "Idempotent registration returns HTTP 200")
        check(
            body["id"] == str(weight_sensor_id),
            "Existing sensor returned",
        )

        status, _ = request(
            "POST",
            weight_path,
            {"unit": "L"},
        )

        check(status == 409, "Conflicting registration returns HTTP 409")

        status, body = request("GET", weight_path)

        check(status == 200, "Weight sensor retrieval returns HTTP 200")
        check(body["unit"] == "kg", "Original sensor unit preserved")

        status, body = request(
            "POST",
            milk_path,
            {"unit": "L"},
        )

        check(status == 201, "Milk sensor creation returns HTTP 201")
        check(
            body
            == {
                "id": str(milk_sensor_id),
                "unit": "L",
            },
            "Correct milk sensor response",
        )

        status, body = request("GET", milk_path)

        check(status == 200, "Milk sensor retrieval returns HTTP 200")
        check(body["unit"] == "L", "Correct milk sensor unit")

        status, _ = request(
            "POST",
            milk_path,
            {"unit": "L"},
        )

        check(status == 200, "Milk sensor registration is idempotent")

        status, _ = request("GET", f"/sensors/{uuid4()}")

        check(status == 404, "Unknown sensor returns HTTP 404")

        for invalid_unit in ("ml", "KG", "l", "", None, 123):
            status, _ = request(
                "POST",
                weight_path,
                {"unit": invalid_unit},
            )

            check(
                status == 422,
                f"Invalid sensor unit rejected: {invalid_unit!r}",
            )

        status, _ = request("POST", weight_path, {})

        check(status == 422, "Missing sensor unit returns HTTP 422")

        status, _ = request(
            "POST",
            weight_path,
            {"unit": "kg", "unknown": True},
        )

        check(status == 422, "Unexpected field returns HTTP 422")

        status, _ = request(
            "POST",
            "/sensors/invalid-uuid",
            {"unit": "kg"},
        )

        check(status == 422, "Invalid POST UUID returns HTTP 422")

        status, _ = request("GET", "/sensors/invalid-uuid")

        check(status == 422, "Invalid GET UUID returns HTTP 422")

        with factory() as session:
            count = session.scalar(
                select(func.count())
                .select_from(Sensor)
                .where(Sensor.id.in_([weight_sensor_id, milk_sensor_id]))
            )

            check(count == 2, "Exactly two test sensors persisted")

            weight_sensor = session.get(Sensor, weight_sensor_id)
            milk_sensor = session.get(Sensor, milk_sensor_id)

            check(
                weight_sensor is not None and weight_sensor.unit == "kg",
                "Correct weight sensor persisted in PostgreSQL",
            )

            check(
                milk_sensor is not None and milk_sensor.unit == "L",
                "Correct milk sensor persisted in PostgreSQL",
            )

    finally:
        with factory() as session:
            session.execute(
                delete(Sensor).where(Sensor.id.in_([weight_sensor_id, milk_sensor_id]))
            )

            session.commit()

        print("[OK] Integration test records removed")

    status, _ = request("GET", weight_path)

    check(status == 404, "Weight test sensor successfully removed")

    status, _ = request("GET", milk_path)

    check(status == 404, "Milk test sensor successfully removed")

    print("[OK] Sensor API integration validation completed")


if __name__ == "__main__":
    main()
