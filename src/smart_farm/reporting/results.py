"""Typed analytical query results."""

from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class DailyMilkProduction:
    """Represent recorded daily milk production for a cow."""

    cow_id: UUID
    daily_milk_liters: float | None
    milk_measurement_count: int
    average_milk_per_measurement: float | None
