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


@dataclass(frozen=True, slots=True)
class RollingAverageWeight:
    """Represent rolling 30-day weight statistics for a cow."""

    cow_id: UUID
    average_weight_30d_kg: float | None
    weight_measurement_count_30d: int
    weight_measurement_days_30d: int


@dataclass(frozen=True, slots=True)
class MilkHistoricalBaseline:
    """Represent historical daily milk statistics."""

    cow_id: UUID
    average_milk_per_measurement_7d: float | None
    average_daily_measurement_count_7d: float | None
    milk_measurement_days_7d: int


@dataclass(frozen=True, slots=True)
class EligibleCow:
    """Represent a cow eligible for historical reporting."""

    cow_id: UUID
    cow_name: str
