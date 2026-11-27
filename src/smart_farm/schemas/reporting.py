"""Pydantic response schemas for analytical reporting."""

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from smart_farm.reporting.indicators import (
    IndicatorStatus,
    IndicatorType,
)


class IndicatorResponse(BaseModel):
    """Represent an individual analytical indicator."""

    model_config = ConfigDict(from_attributes=True)

    indicator: IndicatorType
    status: IndicatorStatus
    threshold_percentage: float
    current_value: float | None
    baseline_value: float | None
    reduction_percentage: float | None


class CowHealthResponse(BaseModel):
    """Represent health and data quality assessments."""

    model_config = ConfigDict(from_attributes=True)

    health_status: IndicatorStatus
    has_data_quality_warning: bool
    weight_loss: IndicatorResponse
    milk_production_drop: IndicatorResponse
    milk_measurement_coverage_drop: IndicatorResponse


class CowDailyReportResponse(BaseModel):
    """Represent consolidated analytical results for a cow."""

    model_config = ConfigDict(from_attributes=True)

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
    health: CowHealthResponse


class DailyReportSummaryResponse(BaseModel):
    """Represent consolidated herd statistics."""

    model_config = ConfigDict(from_attributes=True)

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


class DailyReportResponse(BaseModel):
    """Represent a complete daily analytical report."""

    model_config = ConfigDict(from_attributes=True)

    report_date: date
    generated_at: datetime
    summary: DailyReportSummaryResponse
    cows: tuple[CowDailyReportResponse, ...]
