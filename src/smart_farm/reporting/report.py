"""Consolidated reporting domain models."""

from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID

from smart_farm.reporting.indicators import CowHealthAssessment


@dataclass(frozen=True, slots=True)
class CowDailyReport:
    """Consolidated daily analytical results for a cow."""

    cow_id: UUID
    cow_name: str
    daily_milk_liters: float | None
    milk_measurement_count: int
    average_milk_per_measurement: float | None
    latest_weight_kg: float | None
    latest_weight_at: datetime | None
    average_weight_30d_kg: float | None
    weight_measurement_count_30d: int
    weight_measurement_days_30d: int
    health: CowHealthAssessment


@dataclass(frozen=True, slots=True)
class DailyReportSummary:
    """Aggregate reporting statistics for the eligible herd."""

    eligible_cows: int
    cows_with_milk_data: int
    cows_with_weight_data: int
    cows_with_rolling_weight_data: int
    total_daily_milk_liters: float | None
    total_milk_measurements: int
    average_latest_weight_kg: float | None
    health_alerts: int
    no_health_alerts: int
    insufficient_health_data: int
    data_quality_warnings: int


@dataclass(frozen=True, slots=True)
class DailyReport:
    """Complete daily report for a selected UTC date."""

    report_date: date
    generated_at: datetime
    summary: DailyReportSummary
    cows: tuple[CowDailyReport, ...]
