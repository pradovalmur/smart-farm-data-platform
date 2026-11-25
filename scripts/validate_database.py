"""Validate PostgreSQL schema and integrity constraints."""

from collections.abc import Callable
from datetime import UTC, date, datetime
from functools import partial
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from smart_farm.database.engine import get_engine
from smart_farm.models import Cow, Measurement, Sensor


def expect_integrity_error(
    session: Session,
    operation: Callable[[], None],
    description: str,
    expected_sqlstate: str,
) -> None:
    """Validate an integrity constraint using a savepoint."""
    try:
        with session.begin_nested():
            operation()
            session.flush()
    except IntegrityError as exc:
        sqlstate = getattr(exc.orig, "sqlstate", None)
        if sqlstate != expected_sqlstate:
            raise RuntimeError(
                f"{description}: expected SQLSTATE "
                f"{expected_sqlstate}, received {sqlstate}"
            ) from exc
        print(f"[OK] {description}")
    else:
        raise AssertionError(f"Constraint failed: {description}")


def main() -> None:
    """Execute database integrity validation."""
    engine = get_engine()

    try:
        with Session(engine) as session:
            try:
                cow = Cow(
                    id=uuid4(),
                    name="Integration Test Cow",
                    birthdate=date(2020, 1, 1),
                )

                sensor = Sensor(
                    id=uuid4(),
                    unit="kg",
                )

                session.add_all([cow, sensor])
                session.flush()

                print("[OK] Cow and sensor insertion")

                measured_at = datetime.now(UTC)

                measurement = Measurement(
                    cow_id=cow.id,
                    sensor_id=sensor.id,
                    measured_at=measured_at,
                    value=450.5,
                )

                session.add(measurement)
                session.flush()

                if measurement.id is None:
                    raise RuntimeError("Measurement identity not generated")

                if measurement.ingested_at is None:
                    raise RuntimeError("Ingestion timestamp not generated")

                print("[OK] Measurement insertion")
                print("[OK] Identity and server defaults")

                expect_integrity_error(
                    session,
                    lambda: session.add(
                        Measurement(
                            cow_id=cow.id,
                            sensor_id=sensor.id,
                            measured_at=measured_at,
                            value=450.5,
                        )
                    ),
                    "Duplicate measurement rejected",
                    "23505",
                )

                expect_integrity_error(
                    session,
                    lambda: session.add(
                        Measurement(
                            cow_id=uuid4(),
                            sensor_id=sensor.id,
                            measured_at=measured_at,
                            value=450.5,
                        )
                    ),
                    "Unknown cow rejected",
                    "23503",
                )

                expect_integrity_error(
                    session,
                    lambda: session.add(
                        Measurement(
                            cow_id=cow.id,
                            sensor_id=uuid4(),
                            measured_at=measured_at,
                            value=450.5,
                        )
                    ),
                    "Unknown sensor rejected",
                    "23503",
                )

                def add_invalid_measurement(value: float) -> None:
                    session.add(
                        Measurement(
                            cow_id=cow.id,
                            sensor_id=sensor.id,
                            measured_at=datetime.now(UTC),
                            value=value,
                        )
                    )

                for value in [-1.0, float("nan"), float("inf")]:
                    expect_integrity_error(
                        session,
                        partial(add_invalid_measurement, value),
                        f"Invalid measurement rejected: {value}",
                        "23514",
                    )

                expect_integrity_error(
                    session,
                    lambda: session.add(
                        Sensor(
                            id=uuid4(),
                            unit="xx",
                        )
                    ),
                    "Invalid sensor unit rejected",
                    "23514",
                )

                expect_integrity_error(
                    session,
                    lambda: session.add(
                        Cow(
                            id=uuid4(),
                            name="",
                            birthdate=date(2020, 1, 1),
                        )
                    ),
                    "Empty cow name rejected",
                    "23514",
                )

                expect_integrity_error(
                    session,
                    lambda: session.delete(cow),
                    "Referenced cow deletion rejected",
                    "23503",
                )

                expect_integrity_error(
                    session,
                    lambda: session.delete(sensor),
                    "Referenced sensor deletion rejected",
                    "23503",
                )

                result = session.execute(text("SELECT 1")).scalar_one()

                if result != 1:
                    raise RuntimeError("Transaction is not usable")

                print("[OK] Transaction remains usable")
            finally:
                session.rollback()
                print("[OK] Test transaction rolled back")
    finally:
        engine.dispose()

    print("[OK] Database integrity validation completed")


if __name__ == "__main__":
    main()
