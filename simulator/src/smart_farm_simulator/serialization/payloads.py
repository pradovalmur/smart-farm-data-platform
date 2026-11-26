"""Typed HTTP request payloads."""

from dataclasses import dataclass
from typing import TypedDict


class CowPayload(TypedDict):
    """Cow registration request."""

    name: str
    birthdate: str


class SensorPayload(TypedDict):
    """Sensor registration request."""

    unit: str


class MeasurementPayload(TypedDict):
    """Measurement ingestion request."""

    cow_id: str
    sensor_id: str
    measured_at: str
    value: float | None


@dataclass(frozen=True, slots=True)
class CowRegistration:
    """Cow identifier and registration payload."""

    cow_id: str
    payload: CowPayload


@dataclass(frozen=True, slots=True)
class SensorRegistration:
    """Sensor identifier and registration payload."""

    sensor_id: str
    payload: SensorPayload
