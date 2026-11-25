"""Database operations for sensor measurements."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from smart_farm.models import Measurement


class MeasurementRepository:
    """Manage measurement persistence operations."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def get_by_id(
        self,
        measurement_id: int,
    ) -> Measurement | None:
        """Retrieve a measurement by its identifier."""
        return self.session.get(Measurement, measurement_id)

    def get_by_natural_key(
        self,
        cow_id: UUID,
        sensor_id: UUID,
        measured_at: datetime,
    ) -> Measurement | None:
        """Retrieve a measurement by its natural key."""
        statement = select(Measurement).where(
            Measurement.cow_id == cow_id,
            Measurement.sensor_id == sensor_id,
            Measurement.measured_at == measured_at,
        )

        return self.session.scalars(statement).one_or_none()

    def get_latest_by_cow(
        self,
        cow_id: UUID,
    ) -> Measurement | None:
        """Retrieve the latest measurement for a cow."""
        statement = (
            select(Measurement)
            .where(Measurement.cow_id == cow_id)
            .order_by(
                Measurement.measured_at.desc(),
                Measurement.id.desc(),
            )
            .limit(1)
        )

        return self.session.scalars(statement).one_or_none()

    def create_if_absent(
        self,
        cow_id: UUID,
        sensor_id: UUID,
        measured_at: datetime,
        value: float,
    ) -> Measurement | None:
        """Insert a measurement unless its natural key exists."""
        statement = (
            insert(Measurement)
            .values(
                cow_id=cow_id,
                sensor_id=sensor_id,
                measured_at=measured_at,
                value=value,
            )
            .on_conflict_do_nothing(
                constraint="uq_measurements_sensor_cow_timestamp",
            )
            .returning(Measurement)
        )

        return self.session.scalars(statement).one_or_none()
