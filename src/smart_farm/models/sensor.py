"""Sensor database model."""

from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import CheckConstraint, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from smart_farm.database.base import Base

if TYPE_CHECKING:
    from smart_farm.models.measurement import Measurement


class Sensor(Base):
    """Represent a registered measurement sensor."""

    __tablename__ = "sensors"

    __table_args__ = (
        CheckConstraint(
            "unit IN ('kg', 'L')",
            name="valid_unit",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
    )

    unit: Mapped[str] = mapped_column(
        String(2),
        nullable=False,
    )

    measurements: Mapped[list["Measurement"]] = relationship(
        back_populates="sensor",
        passive_deletes="all",
    )
