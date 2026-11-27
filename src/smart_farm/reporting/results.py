"""Typed analytical query results."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True, slots=True)
class DailyMilkProduction:
    """Represent recorded daily milk production for a cow."""

    cow_id: UUID
    daily_milk_liters: float | None
    milk_measurement_count: int
    average_milk_per_measurement: float | None


@dataclass(frozen=True, slots=True)
class LatestCowWeight:
    """Represent the latest valid weight for a cow."""

    cow_id: UUID
    latest_weight_kg: float | None
    latest_weight_at: datetime | None
