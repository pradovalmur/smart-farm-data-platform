"""Database operations for sensor entities."""

from uuid import UUID

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from smart_farm.models import Sensor


class SensorRepository:
    """Manage sensor persistence operations."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def get_by_id(self, sensor_id: UUID) -> Sensor | None:
        """Retrieve a sensor by its identifier."""
        return self.session.get(Sensor, sensor_id)

    def create_if_absent(
        self,
        sensor_id: UUID,
        unit: str,
    ) -> Sensor | None:
        """Insert a sensor unless its identifier already exists."""
        statement = (
            insert(Sensor)
            .values(
                id=sensor_id,
                unit=unit,
            )
            .on_conflict_do_nothing(
                index_elements=[Sensor.id],
            )
            .returning(Sensor)
        )

        return self.session.scalars(statement).one_or_none()
