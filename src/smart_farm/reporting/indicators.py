"""Typed health and data quality indicator results."""

from dataclasses import dataclass
from enum import StrEnum


class IndicatorStatus(StrEnum):
    """Possible indicator evaluation states."""

    ALERT = "alert"
    NO_ALERT = "no_alert"
    INSUFFICIENT_DATA = "insufficient_data"


class IndicatorType(StrEnum):
    """Supported analytical indicators."""

    WEIGHT_LOSS = "weight_loss"
    MILK_PRODUCTION_DROP = "milk_production_drop"
    MILK_MEASUREMENT_COVERAGE_DROP = "milk_measurement_coverage_drop"


@dataclass(frozen=True, slots=True)
class IndicatorResult:
    """Represent the evaluation of an individual indicator."""

    indicator: IndicatorType
    status: IndicatorStatus
    threshold_percentage: float
    current_value: float | None
    baseline_value: float | None
    reduction_percentage: float | None


@dataclass(frozen=True, slots=True)
class CowHealthAssessment:
    """Represent health and data quality evaluations."""

    weight_loss: IndicatorResult
    milk_production_drop: IndicatorResult
    milk_measurement_coverage_drop: IndicatorResult

    @property
    def health_status(self) -> IndicatorStatus:
        """Return the combined health indicator status."""
        statuses = (
            self.weight_loss.status,
            self.milk_production_drop.status,
        )

        if IndicatorStatus.ALERT in statuses:
            return IndicatorStatus.ALERT

        if IndicatorStatus.INSUFFICIENT_DATA in statuses:
            return IndicatorStatus.INSUFFICIENT_DATA

        return IndicatorStatus.NO_ALERT

    @property
    def has_data_quality_warning(self) -> bool:
        """Return whether a data quality warning was raised."""
        return self.milk_measurement_coverage_drop.status == IndicatorStatus.ALERT
