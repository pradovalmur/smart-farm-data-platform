"""Sensor measurement database model."""

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Double,
    ForeignKey,
    Identity,
    Index,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from smart_farm.database.base import Base

if TYPE_CHECKING:
    from smart_farm.models.cow import Cow
    from smart_farm.models.sensor import Sensor


class Measurement(Base):
    """Represent a historical sensor measurement."""

    __tablename__ = "measurements"

    __table_args__ = (
        CheckConstraint(
            "value >= 0 AND value < 'Infinity'::double precision",
            name="valid_value",
        ),
        UniqueConstraint(
            "sensor_id",
            "cow_id",
            "measured_at",
            name="uq_measurements_sensor_cow_timestamp",
        ),
        Index(
            "ix_measurements_cow_timestamp",
            "cow_id",
            "measured_at",
        ),
        Index(
            "ix_measurements_timestamp",
            "measured_at",
        ),
    )

    id: Mapped[int] = mapped_column(
        BigInteger,
        Identity(),
        primary_key=True,
    )

    cow_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("cows.id", ondelete="RESTRICT"),
        nullable=False,
    )

    sensor_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sensors.id", ondelete="RESTRICT"),
        nullable=False,
    )

    measured_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    value: Mapped[float] = mapped_column(
        Double,
        nullable=False,
    )

    ingested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    cow: Mapped["Cow"] = relationship(
        back_populates="measurements",
    )

    sensor: Mapped["Sensor"] = relationship(
        back_populates="measurements",
    )
