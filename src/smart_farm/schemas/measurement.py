"""Pydantic schemas for sensor measurements."""

from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)

from smart_farm.schemas.sensor import SensorUnit


class MeasurementCreate(BaseModel):
    """Validate incoming sensor measurements."""

    model_config = ConfigDict(extra="forbid")

    cow_id: UUID
    sensor_id: UUID
    measured_at: AwareDatetime
    value: Annotated[
        float,
        Field(
            ge=0,
            allow_inf_nan=False,
            strict=True,
        ),
    ]

    @field_validator("measured_at")
    @classmethod
    def normalize_timestamp(cls, value: datetime) -> datetime:
        """Normalize measurement timestamps to UTC."""
        return value.astimezone(UTC)


class MeasurementResponse(BaseModel):
    """Represent a persisted sensor measurement."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    cow_id: UUID
    sensor_id: UUID
    measured_at: AwareDatetime
    value: float
    ingested_at: AwareDatetime


class MeasurementDetailResponse(MeasurementResponse):
    """Represent a measurement with its sensor unit."""

    unit: SensorUnit
