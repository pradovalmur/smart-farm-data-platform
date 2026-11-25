"""Pydantic schemas for cow entities."""

from datetime import date
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from smart_farm.schemas.measurement import MeasurementDetailResponse


class CowCreate(BaseModel):
    """Validate incoming cow registration data."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    name: Annotated[str, Field(min_length=1, max_length=255)]
    birthdate: date

    @field_validator("birthdate")
    @classmethod
    def validate_birthdate(cls, value: date) -> date:
        """Reject future birthdates."""
        if value > date.today():
            raise ValueError("Birthdate cannot be in the future")

        return value


class CowResponse(BaseModel):
    """Represent a registered cow."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    birthdate: date


class CowDetailResponse(CowResponse):
    """Represent a cow with its latest sensor measurement."""

    latest_measurement: MeasurementDetailResponse | None = None
