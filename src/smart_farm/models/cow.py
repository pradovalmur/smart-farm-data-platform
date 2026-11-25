"""Cow database model."""

from datetime import date
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import CheckConstraint, Date, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from smart_farm.database.base import Base

if TYPE_CHECKING:
    from smart_farm.models.measurement import Measurement


class Cow(Base):
    """Represent a cow registered in the platform."""

    __tablename__ = "cows"

    __table_args__ = (
        CheckConstraint(
            "length(trim(name)) > 0",
            name="name_not_empty",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
    )

    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    birthdate: Mapped[date] = mapped_column(
        Date,
        nullable=False,
    )

    measurements: Mapped[list["Measurement"]] = relationship(
        back_populates="cow",
        passive_deletes="all",
    )
