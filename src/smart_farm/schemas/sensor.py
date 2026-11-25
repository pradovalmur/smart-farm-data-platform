"""Pydantic schemas for sensor entities."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

type SensorUnit = Literal["kg", "L"]


class SensorCreate(BaseModel):
    """Validate incoming sensor registration data."""

    model_config = ConfigDict(extra="forbid")

    unit: SensorUnit


class SensorResponse(BaseModel):
    """Represent a registered sensor."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    unit: SensorUnit
