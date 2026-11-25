"""Business operations for sensor measurements."""

from sqlalchemy.orm import Session

from smart_farm.core.exceptions import (
    CowNotFoundError,
    InvalidMeasurementError,
    MeasurementConflictError,
    SensorNotFoundError,
)
from smart_farm.models import Measurement
from smart_farm.repositories import (
    CowRepository,
    MeasurementRepository,
    SensorRepository,
)
from smart_farm.schemas import MeasurementCreate


class MeasurementService:
    """Manage measurement ingestion and business validation."""

    def __init__(self, session: Session) -> None:
        self.session = session
        self.repository = MeasurementRepository(session)
        self.cow_repository = CowRepository(session)
        self.sensor_repository = SensorRepository(session)

    def register(self, data: MeasurementCreate) -> Measurement:
        """Register a measurement using idempotent semantics."""
        try:
            cow = self.cow_repository.get_by_id(data.cow_id)

            if cow is None:
                raise CowNotFoundError(f"Cow {data.cow_id} not found")

            sensor = self.sensor_repository.get_by_id(data.sensor_id)

            if sensor is None:
                raise SensorNotFoundError(f"Sensor {data.sensor_id} not found")

            if sensor.unit == "kg" and data.value == 0:
                raise InvalidMeasurementError(
                    "Weight measurements must be greater than zero"
                )

            measurement = self.repository.create_if_absent(
                cow_id=data.cow_id,
                sensor_id=data.sensor_id,
                measured_at=data.measured_at,
                value=data.value,
            )

            if measurement is None:
                measurement = self.repository.get_by_natural_key(
                    cow_id=data.cow_id,
                    sensor_id=data.sensor_id,
                    measured_at=data.measured_at,
                )

                if measurement is None:
                    raise RuntimeError("Conflicting measurement could not be retrieved")

                if measurement.value != data.value:
                    raise MeasurementConflictError(
                        "Measurement already exists with a different value"
                    )

            self.session.commit()

            return measurement

        except Exception:
            self.session.rollback()
            raise
