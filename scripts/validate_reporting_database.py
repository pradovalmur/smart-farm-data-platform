"""Validate reporting queries against a real PostgreSQL database."""

from datetime import UTC, date, datetime, timedelta
from math import isclose
from uuid import uuid4

from sqlalchemy import delete, event, text

from smart_farm.core.config import ReportingSettings
from smart_farm.database.engine import get_engine
from smart_farm.database.reporting import reporting_session
from smart_farm.database.session import get_session_factory
from smart_farm.models import Cow, Measurement, Sensor
from smart_farm.reporting.indicators import IndicatorStatus
from smart_farm.repositories.reporting import ReportingRepository
from smart_farm.services.health_indicators import HealthIndicatorService
from smart_farm.services.reporting import ReportingService


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def main() -> None:
    report_date = date(2024, 7, 10)
    start = datetime(2024, 7, 10, tzinfo=UTC)

    cow_id = uuid4()
    empty_cow_id = uuid4()
    future_cow_id = uuid4()
    milk_sensor_id = uuid4()
    weight_sensor_id = uuid4()

    cow_ids = [cow_id, empty_cow_id, future_cow_id]
    sensor_ids = [milk_sensor_id, weight_sensor_id]

    factory = get_session_factory()
    engine = get_engine()

    settings = ReportingSettings(
        weight_loss_threshold=5.0,
        milk_production_drop_threshold=20.0,
        milk_coverage_drop_threshold=30.0,
        weight_min_history_days=7,
        milk_min_history_days=5,
    )

    statements: list[str] = []

    def capture_sql(*args: object) -> None:
        statements.append(str(args[2]))

    try:
        with factory.begin() as session:
            session.add_all(
                [
                    Cow(
                        id=cow_id,
                        name="Reporting integration cow",
                        birthdate=date(2000, 1, 1),
                    ),
                    Cow(
                        id=empty_cow_id,
                        name="Reporting integration empty cow",
                        birthdate=date(2000, 1, 1),
                    ),
                    Cow(
                        id=future_cow_id,
                        name="Reporting integration future cow",
                        birthdate=report_date + timedelta(days=1),
                    ),
                    Sensor(id=milk_sensor_id, unit="L"),
                    Sensor(id=weight_sensor_id, unit="kg"),
                ]
            )

            session.flush()

            for offset in range(1, 8):
                day = start - timedelta(days=offset)

                session.add_all(
                    [
                        Measurement(
                            cow_id=cow_id,
                            sensor_id=milk_sensor_id,
                            measured_at=day,
                            value=5.0,
                        ),
                        Measurement(
                            cow_id=cow_id,
                            sensor_id=milk_sensor_id,
                            measured_at=day + timedelta(hours=12),
                            value=5.0,
                        ),
                        Measurement(
                            cow_id=cow_id,
                            sensor_id=weight_sensor_id,
                            measured_at=day,
                            value=550.0,
                        ),
                    ]
                )

            session.add_all(
                [
                    # Outside the rolling 30-day window.
                    Measurement(
                        cow_id=cow_id,
                        sensor_id=weight_sensor_id,
                        measured_at=start - timedelta(days=30),
                        value=900.0,
                    ),
                    # First instant of the rolling window.
                    Measurement(
                        cow_id=cow_id,
                        sensor_id=weight_sensor_id,
                        measured_at=start - timedelta(days=29),
                        value=550.0,
                    ),
                    # Valid zero milk production.
                    Measurement(
                        cow_id=cow_id,
                        sensor_id=milk_sensor_id,
                        measured_at=start,
                        value=0.0,
                    ),
                    Measurement(
                        cow_id=cow_id,
                        sensor_id=weight_sensor_id,
                        measured_at=start + timedelta(hours=10),
                        value=450.0,
                    ),
                    # Exclusive upper boundary of the daily report.
                    Measurement(
                        cow_id=cow_id,
                        sensor_id=milk_sensor_id,
                        measured_at=start + timedelta(days=1),
                        value=99.0,
                    ),
                    Measurement(
                        cow_id=cow_id,
                        sensor_id=weight_sensor_id,
                        measured_at=start + timedelta(days=1),
                        value=800.0,
                    ),
                ]
            )

        print("[OK] Synthetic reporting dataset created")

        with reporting_session() as session:
            isolation = session.execute(text("SHOW transaction_isolation")).scalar_one()

            read_only = session.execute(text("SHOW transaction_read_only")).scalar_one()

            require(isolation == "repeatable read", "Invalid isolation")
            require(read_only == "on", "Transaction is not read-only")

            repository = ReportingRepository(session)
            service = ReportingService(
                repository,
                HealthIndicatorService(settings),
            )

            event.listen(
                engine,
                "before_cursor_execute",
                capture_sql,
            )

            try:
                report = service.generate_daily_report(report_date)
            finally:
                event.remove(
                    engine,
                    "before_cursor_execute",
                    capture_sql,
                )

            require(
                len(statements) == 5,
                f"Expected five analytical queries, got {len(statements)}",
            )

            cows = {cow.cow_id: cow for cow in report.cows}

            require(cow_id in cows, "Expected cow missing")
            require(empty_cow_id in cows, "Empty cow missing")
            require(future_cow_id not in cows, "Future cow included")

            cow = cows[cow_id]
            empty = cows[empty_cow_id]

            require(cow.daily_milk_liters == 0.0, "Invalid milk total")
            require(cow.milk_measurement_count == 1, "Invalid milk count")
            require(cow.latest_weight_kg == 450.0, "Invalid latest weight")
            require(
                cow.latest_weight_at == start + timedelta(hours=10),
                "Invalid latest weight timestamp",
            )

            average = cow.average_weight_30d_kg

            require(average is not None, "Missing rolling average")

            if average is not None:
                require(
                    isclose(average, (8 * 550 + 450) / 9),
                    "Invalid rolling average",
                )

            require(
                cow.weight_measurement_count_30d == 9,
                "Invalid rolling count",
            )
            require(
                cow.weight_measurement_days_30d == 9,
                "Invalid rolling coverage",
            )

            require(
                cow.health.weight_loss.status == IndicatorStatus.ALERT,
                "Weight loss alert missing",
            )
            require(
                cow.health.milk_production_drop.status == IndicatorStatus.ALERT,
                "Milk production alert missing",
            )
            require(
                cow.health.has_data_quality_warning,
                "Coverage warning missing",
            )

            require(empty.daily_milk_liters is None, "Missing milk not null")
            require(empty.latest_weight_kg is None, "Missing weight not null")
            require(
                empty.average_weight_30d_kg is None,
                "Missing rolling average not null",
            )
            require(
                empty.health.health_status == IndicatorStatus.INSUFFICIENT_DATA,
                "Invalid missing-data health status",
            )

            print("[OK] Reporting date boundaries")
            print("[OK] Milk, latest weight and rolling average")
            print("[OK] Health indicators and missing data")
            print("[OK] Five analytical queries")

            # Commit a new measurement through a different connection.
            with factory.begin() as writer:
                writer.add(
                    Measurement(
                        cow_id=cow_id,
                        sensor_id=milk_sensor_id,
                        measured_at=start + timedelta(hours=12),
                        value=4.0,
                    )
                )

            unchanged = service.generate_daily_report(report_date)

            require(
                unchanged.cows == report.cows,
                "Concurrent write changed the reporting snapshot",
            )
            require(
                unchanged.summary == report.summary,
                "Concurrent write changed the report summary",
            )

            print("[OK] Concurrent ingestion snapshot consistency")

        # A new transaction must see the committed measurement.
        with reporting_session() as session:
            fresh = ReportingService(
                ReportingRepository(session),
                HealthIndicatorService(settings),
            ).generate_daily_report(report_date)

            current = next(cow for cow in fresh.cows if cow.cow_id == cow_id)

            require(current.daily_milk_liters == 4.0, "New data not visible")
            require(current.milk_measurement_count == 2, "Invalid new count")

        print("[OK] New transaction sees committed measurements")

    finally:
        with factory.begin() as session:
            session.execute(delete(Measurement).where(Measurement.cow_id.in_(cow_ids)))
            session.execute(delete(Cow).where(Cow.id.in_(cow_ids)))
            session.execute(delete(Sensor).where(Sensor.id.in_(sensor_ids)))

        print("[OK] Synthetic reporting dataset removed")

    print("[OK] PostgreSQL reporting integration tests passed")


main()
