"""Database operations for cow entities."""

from datetime import date
from uuid import UUID

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from smart_farm.models import Cow


class CowRepository:
    """Manage cow persistence operations."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def get_by_id(self, cow_id: UUID) -> Cow | None:
        """Retrieve a cow by its identifier."""
        return self.session.get(Cow, cow_id)

    def create_if_absent(
        self,
        cow_id: UUID,
        name: str,
        birthdate: date,
    ) -> Cow | None:
        """Insert a cow unless its identifier already exists."""
        statement = (
            insert(Cow)
            .values(
                id=cow_id,
                name=name,
                birthdate=birthdate,
            )
            .on_conflict_do_nothing(
                index_elements=[Cow.id],
            )
            .returning(Cow)
        )

        return self.session.scalars(statement).one_or_none()
