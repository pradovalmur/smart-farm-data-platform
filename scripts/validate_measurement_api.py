"""Validate measurement HTTP endpoints against PostgreSQL."""

import json
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from uuid import uuid4

from sqlalchemy import delete, select

from smart_farm.database.session import get_session_factory
from smart_farm.models import Cow, Measurement, Sensor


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
    """Validate measurement ingestion and persistence."""
    factory = get_session_factory()

    cow_id = uuid4()
    weight_sensor_id = uuid4()
    milk_sensor_id = uuid4()
    unknown_id = uuid4()

    sensor_ids = [weight_sensor_id, milk_sensor_id]

    cow_path = f"/cows/{cow_id}"
    measurement_path = "/measurements"

    weight_payload: dict[str, object] = {
        "cow_id": str(cow_id),
        "sensor_id": str(weight_sensor_id),
        "measured_at": "2024-07-10T10:00:00Z",
        "value": 450.5,
    }

    milk_payload: dict[str, object] = {
        "cow_id": str(cow_id),
        "sensor_id": str(milk_sensor_id),
        "measured_at": "2024-07-10T11:00:00Z",
        "value": 12.5,
    }

    try:
        status, _ = request(
            "POST",
            cow_path,
            {
                "name": "Measurement Integration Test Cow",
                "birthdate": "2020-01-01",
            },
        )

        check(status == 201, "Test cow registered")

        status, _ = request(
            "POST",
            f"/sensors/{weight_sensor_id}",
            {"unit": "kg"},
        )

        check(status == 201, "Weight sensor registered")

        status, _ = request(
            "POST",
            f"/sensors/{milk_sensor_id}",
            {"unit": "L"},
        )

        check(status == 201, "Milk sensor registered")

        status, weight_response = request(
            "POST",
            measurement_path,
            weight_payload,
        )

        check(status == 201, "Weight measurement returns HTTP 201")
        check(
            weight_response["value"] == 450.5,
            "Correct weight measurement value",
        )

        status, body = request(
            "POST",
            measurement_path,
            weight_payload,
        )

        check(status == 200, "Idempotent measurement returns HTTP 200")
        check(
            body == weight_response,
            "Idempotent measurement response preserved",
        )

        status, body = request(
            "POST",
            measurement_path,
            {
                **weight_payload,
                "measured_at": "2024-07-10T11:00:00+01:00",
            },
        )

        check(status == 200, "Equivalent timezone returns HTTP 200")
        check(
            body == weight_response,
            "Timestamp normalization preserves idempotency",
        )

        status, _ = request(
            "POST",
            measurement_path,
            {**weight_payload, "value": 460.0},
        )

        check(status == 409, "Conflicting measurement returns HTTP 409")

        status, _ = request(
            "POST",
            measurement_path,
            milk_payload,
        )

        check(status == 201, "Milk measurement returns HTTP 201")

        status, _ = request(
            "POST",
            measurement_path,
            {
                **weight_payload,
                "measured_at": "2024-07-10T12:00:00Z",
                "value": 0,
            },
        )

        check(status == 422, "Zero weight returns HTTP 422")

        status, zero_milk_response = request(
            "POST",
            measurement_path,
            {
                **milk_payload,
                "measured_at": "2024-07-10T12:00:00Z",
                "value": 0,
            },
        )

        check(status == 201, "Zero milk returns HTTP 201")
        check(
            zero_milk_response["value"] == 0.0,
            "Zero milk measurement accepted",
        )

        for invalid_value in (-10, None, "450.5", True, "NaN", "Infinity"):
            status, _ = request(
                "POST",
                measurement_path,
                {
                    **milk_payload,
                    "measured_at": "2024-07-10T13:00:00Z",
                    "value": invalid_value,
                },
            )

            check(
                status == 422,
                f"Invalid measurement rejected: {invalid_value!r}",
            )

        status, _ = request(
            "POST",
            measurement_path,
            {**weight_payload, "cow_id": str(unknown_id)},
        )

        check(status == 404, "Unknown cow returns HTTP 404")

        status, _ = request(
            "POST",
            measurement_path,
            {**weight_payload, "sensor_id": str(unknown_id)},
        )

        check(status == 404, "Unknown sensor returns HTTP 404")

        # Concurrent requests must create exactly one measurement.
        concurrent_payload = {
            **weight_payload,
            "measured_at": "2024-07-10T09:00:00Z",
            "value": 449.0,
        }

        def send_measurement(
            _: int,
        ) -> tuple[int, dict[str, object]]:
            return request(
                "POST",
                measurement_path,
                concurrent_payload,
            )

        with ThreadPoolExecutor(max_workers=10) as executor:
            results = list(executor.map(send_measurement, range(20)))

        statuses = [status for status, _ in results]

        check(
            statuses.count(201) == 1,
            "Concurrent requests create exactly one measurement",
        )

        check(
            statuses.count(200) == 19,
            "Remaining concurrent requests are idempotent",
        )

        first_response = results[0][1]

        check(
            all(body == first_response for _, body in results),
            "Concurrent responses reference the same measurement",
        )

        # The newest event must not depend on ingestion order.
        status, body = request("GET", cow_path)

        check(status == 200, "Cow retrieval returns HTTP 200")

        latest = body["latest_measurement"]

        if not isinstance(latest, dict):
            raise RuntimeError("Latest measurement missing")

        check(
            latest["id"] == zero_milk_response["id"],
            "Latest measurement ordered by event timestamp",
        )

        check(latest["value"] == 0.0, "Correct latest measurement value")
        check(latest["unit"] == "L", "Correct latest measurement unit")

        with factory() as session:
            measurements = session.scalars(
                select(Measurement)
                .where(Measurement.cow_id == cow_id)
                .order_by(Measurement.measured_at)
            ).all()

            check(
                len(measurements) == 4,
                "Exactly four valid measurements persisted",
            )

            check(
                [m.value for m in measurements] == [449.0, 450.5, 12.5, 0.0],
                "Correct measurement values persisted in PostgreSQL",
            )

    finally:
        with factory() as session:
            session.execute(
                delete(Measurement).where(
                    Measurement.cow_id == cow_id,
                    Measurement.sensor_id.in_(sensor_ids),
                )
            )

            session.execute(delete(Sensor).where(Sensor.id.in_(sensor_ids)))

            session.execute(delete(Cow).where(Cow.id == cow_id))

            session.commit()

        print("[OK] Integration test records removed")

    status, _ = request("GET", cow_path)

    check(status == 404, "Test cow successfully removed")

    for sensor_id in sensor_ids:
        status, _ = request("GET", f"/sensors/{sensor_id}")

        check(status == 404, "Test sensor successfully removed")

    print("[OK] Measurement API integration validation completed")


if __name__ == "__main__":
    main()
