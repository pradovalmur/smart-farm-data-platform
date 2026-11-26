"""Business operations for sensor entities."""

from uuid import UUID

from sqlalchemy.orm import Session

from smart_farm.core.exceptions import (
    SensorConflictError,
    SensorNotFoundError,
)
from smart_farm.models import Sensor
from smart_farm.repositories import SensorRepository
from smart_farm.schemas import SensorCreate
from smart_farm.services.results import RegistrationResult


class SensorService:
    """Manage sensor registration and retrieval."""

    def __init__(self, session: Session) -> None:
        self.session = session
        self.repository = SensorRepository(session)

    def register(
        self,
        sensor_id: UUID,
        data: SensorCreate,
    ) -> Sensor:
        """Register a sensor using idempotent semantics."""
        return self.register_with_result(sensor_id, data).entity

    def register_with_result(
        self,
        sensor_id: UUID,
        data: SensorCreate,
    ) -> RegistrationResult[Sensor]:
        """Register a sensor and report whether it was created."""
        try:
            sensor = self.repository.create_if_absent(
                sensor_id=sensor_id,
                unit=data.unit,
            )

            created = sensor is not None

            if sensor is None:
                sensor = self.get_by_id(sensor_id)

                if sensor.unit != data.unit:
                    raise SensorConflictError(
                        f"Sensor {sensor_id} already exists with different data"
                    )

            self.session.commit()

            return RegistrationResult(
                entity=sensor,
                created=created,
            )

        except Exception:
            self.session.rollback()
            raise

    def get_by_id(self, sensor_id: UUID) -> Sensor:
        """Retrieve a registered sensor."""
        sensor = self.repository.get_by_id(sensor_id)

        if sensor is None:
            raise SensorNotFoundError(f"Sensor {sensor_id} not found")

        return sensor
