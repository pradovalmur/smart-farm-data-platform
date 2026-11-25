"""Validate application services against PostgreSQL."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from uuid import uuid4

from sqlalchemy import delete, func, select

from smart_farm.core.exceptions import (
    CowConflictError,
    CowNotFoundError,
    DomainError,
    InvalidMeasurementError,
    MeasurementConflictError,
    SensorConflictError,
    SensorNotFoundError,
)
from smart_farm.database.session import get_session_factory
from smart_farm.models import Cow, Measurement, Sensor
from smart_farm.schemas import (
    CowCreate,
    MeasurementCreate,
    SensorCreate,
)
from smart_farm.services import (
    CowService,
    MeasurementService,
    SensorService,
)


def check(condition: bool, description: str) -> None:
    """Validate a condition without relying on assertions."""
    if not condition:
        raise RuntimeError(f"Validation failed: {description}")

    print(f"[OK] {description}")


def expect_error(
    operation: Callable[[], object],
    expected: type[DomainError],
    description: str,
) -> None:
    """Validate an expected domain exception."""
    try:
        operation()
    except expected:
        print(f"[OK] {description}")
    else:
        raise RuntimeError(f"Expected exception: {expected.__name__}")


def main() -> None:
    """Execute service integration and concurrency validation."""
    factory = get_session_factory()

    cow_id = uuid4()
    weight_sensor_id = uuid4()
    milk_sensor_id = uuid4()

    timestamp = datetime.now(UTC)

    cow_data = CowCreate(
        name="Integration Test Cow",
        birthdate=date(2020, 1, 1),
    )

    weight_data = MeasurementCreate(
        cow_id=cow_id,
        sensor_id=weight_sensor_id,
        measured_at=timestamp,
        value=450.5,
    )

    milk_data = MeasurementCreate(
        cow_id=cow_id,
        sensor_id=milk_sensor_id,
        measured_at=timestamp + timedelta(seconds=1),
        value=0.0,
    )

    concurrent_data = MeasurementCreate(
        cow_id=cow_id,
        sensor_id=weight_sensor_id,
        measured_at=timestamp + timedelta(seconds=2),
        value=451.5,
    )

    try:
        with factory() as session:
            cows = CowService(session)
            sensors = SensorService(session)
            measurements = MeasurementService(session)

            cow = cows.register(cow_id, cow_data)

            check(cow.id == cow_id, "Cow registration")

            check(
                cows.register(cow_id, cow_data).id == cow_id,
                "Cow registration idempotency",
            )

            expect_error(
                lambda: cows.register(
                    cow_id,
                    CowCreate(
                        name="Conflicting Cow",
                        birthdate=cow_data.birthdate,
                    ),
                ),
                CowConflictError,
                "Conflicting cow rejected",
            )

            sensors.register(
                weight_sensor_id,
                SensorCreate(unit="kg"),
            )

            sensors.register(
                milk_sensor_id,
                SensorCreate(unit="L"),
            )

            check(
                sensors.register(
                    weight_sensor_id,
                    SensorCreate(unit="kg"),
                ).id
                == weight_sensor_id,
                "Sensor registration idempotency",
            )

            expect_error(
                lambda: sensors.register(
                    weight_sensor_id,
                    SensorCreate(unit="L"),
                ),
                SensorConflictError,
                "Conflicting sensor rejected",
            )

            expect_error(
                lambda: cows.get_by_id(uuid4()),
                CowNotFoundError,
                "Unknown cow rejected",
            )

            expect_error(
                lambda: sensors.get_by_id(uuid4()),
                SensorNotFoundError,
                "Unknown sensor rejected",
            )

            expect_error(
                lambda: measurements.register(
                    weight_data.model_copy(update={"cow_id": uuid4()})
                ),
                CowNotFoundError,
                "Measurement with unknown cow rejected",
            )

            expect_error(
                lambda: measurements.register(
                    weight_data.model_copy(update={"sensor_id": uuid4()})
                ),
                SensorNotFoundError,
                "Measurement with unknown sensor rejected",
            )

            expect_error(
                lambda: measurements.register(
                    weight_data.model_copy(update={"value": 0.0})
                ),
                InvalidMeasurementError,
                "Zero weight rejected",
            )

            weight = measurements.register(weight_data)
            weight_id = weight.id

            check(
                weight.value == 450.5,
                "Valid weight measurement persisted",
            )

            check(
                measurements.register(weight_data).id == weight_id,
                "Measurement idempotency",
            )

            expect_error(
                lambda: measurements.register(
                    weight_data.model_copy(update={"value": 500.0})
                ),
                MeasurementConflictError,
                "Conflicting measurement rejected",
            )

            milk = measurements.register(milk_data)

            check(
                milk.value == 0.0,
                "Zero milk production accepted",
            )

            latest = cows.get_latest_measurement(cow_id)

            check(
                latest is not None and latest.id == milk.id,
                "Latest measurement retrieval",
            )

        def register_concurrently(_: int) -> int:
            """Register a measurement in an independent session."""
            with factory() as session:
                result = MeasurementService(session).register(concurrent_data)
                return result.id

        with ThreadPoolExecutor(max_workers=10) as executor:
            identifiers = list(executor.map(register_concurrently, range(20)))

        check(
            len(set(identifiers)) == 1,
            "Concurrent requests returned the same measurement ID",
        )

        with factory() as session:
            count = session.scalar(
                select(func.count())
                .select_from(Measurement)
                .where(
                    Measurement.cow_id == cow_id,
                    Measurement.sensor_id == weight_sensor_id,
                    Measurement.measured_at == concurrent_data.measured_at,
                )
            )

            check(
                count == 1,
                "Concurrent requests persisted exactly one record",
            )

            total = session.scalar(
                select(func.count())
                .select_from(Measurement)
                .where(Measurement.cow_id == cow_id)
            )

            check(
                total == 3,
                "Expected total of three persisted measurements",
            )

    finally:
        with factory() as session:
            session.execute(delete(Measurement).where(Measurement.cow_id == cow_id))

            session.execute(
                delete(Sensor).where(Sensor.id.in_([weight_sensor_id, milk_sensor_id]))
            )

            session.execute(delete(Cow).where(Cow.id == cow_id))

            session.commit()

        print("[OK] Integration test records removed")

    print("[OK] Service integration validation completed")


if __name__ == "__main__":
    main()
