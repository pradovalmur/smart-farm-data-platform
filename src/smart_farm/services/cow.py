"""Business operations for cow entities."""

from uuid import UUID

from sqlalchemy.orm import Session

from smart_farm.core.exceptions import (
    CowConflictError,
    CowNotFoundError,
)
from smart_farm.models import Cow, Measurement
from smart_farm.repositories import (
    CowRepository,
    MeasurementRepository,
)
from smart_farm.schemas import CowCreate
from smart_farm.services.results import RegistrationResult


class CowService:
    """Manage cow registration and retrieval."""

    def __init__(self, session: Session) -> None:
        self.session = session
        self.repository = CowRepository(session)
        self.measurement_repository = MeasurementRepository(session)

    def register(self, cow_id: UUID, data: CowCreate) -> Cow:
        """Register a cow using idempotent semantics."""
        return self.register_with_result(cow_id, data).entity

    def register_with_result(
        self,
        cow_id: UUID,
        data: CowCreate,
    ) -> RegistrationResult[Cow]:
        """Register a cow and report whether it was created."""
        try:
            cow = self.repository.create_if_absent(
                cow_id=cow_id,
                name=data.name,
                birthdate=data.birthdate,
            )

            created = cow is not None

            if cow is None:
                cow = self.get_by_id(cow_id)

                if cow.name != data.name or cow.birthdate != data.birthdate:
                    raise CowConflictError(
                        f"Cow {cow_id} already exists with different data"
                    )

            self.session.commit()

            return RegistrationResult(entity=cow, created=created)

        except Exception:
            self.session.rollback()
            raise

    def get_by_id(self, cow_id: UUID) -> Cow:
        """Retrieve a registered cow."""
        cow = self.repository.get_by_id(cow_id)

        if cow is None:
            raise CowNotFoundError(f"Cow {cow_id} not found")

        return cow

    def get_latest_measurement(
        self,
        cow_id: UUID,
    ) -> Measurement | None:
        """Retrieve the latest measurement of a registered cow."""
        self.get_by_id(cow_id)

        return self.measurement_repository.get_latest_by_cow(cow_id)
