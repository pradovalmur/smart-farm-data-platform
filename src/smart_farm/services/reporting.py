"""Consolidated daily reporting service."""

from datetime import UTC, date, datetime
from math import fsum
from statistics import mean

from smart_farm.reporting.indicators import IndicatorStatus
from smart_farm.reporting.report import (
    CowDailyReport,
    DailyReport,
    DailyReportSummary,
)
from smart_farm.repositories.reporting import ReportingRepository
from smart_farm.services.health_indicators import HealthIndicatorService


class ReportingService:
    """Build consolidated reports from analytical query results."""

    def __init__(
        self,
        repository: ReportingRepository,
        health_service: HealthIndicatorService,
    ) -> None:
        self.repository = repository
        self.health_service = health_service

    @staticmethod
    def _build_summary(
        cows: tuple[CowDailyReport, ...],
    ) -> DailyReportSummary:
        """Aggregate individual reporting results."""
        milk_values = [
            cow.daily_milk_liters for cow in cows if cow.daily_milk_liters is not None
        ]

        weight_values = [
            cow.latest_weight_kg for cow in cows if cow.latest_weight_kg is not None
        ]

        return DailyReportSummary(
            eligible_cows=len(cows),
            cows_with_milk_data=len(milk_values),
            cows_with_weight_data=len(weight_values),
            cows_with_rolling_weight_data=sum(
                cow.average_weight_30d_kg is not None for cow in cows
            ),
            total_daily_milk_liters=(fsum(milk_values) if milk_values else None),
            total_milk_measurements=sum(cow.milk_measurement_count for cow in cows),
            average_latest_weight_kg=(mean(weight_values) if weight_values else None),
            health_alerts=sum(
                cow.health.health_status == IndicatorStatus.ALERT for cow in cows
            ),
            no_health_alerts=sum(
                cow.health.health_status == IndicatorStatus.NO_ALERT for cow in cows
            ),
            insufficient_health_data=sum(
                cow.health.health_status == IndicatorStatus.INSUFFICIENT_DATA
                for cow in cows
            ),
            data_quality_warnings=sum(
                cow.health.has_data_quality_warning for cow in cows
            ),
        )

    def generate_daily_report(
        self,
        report_date: date,
    ) -> DailyReport:
        """Generate a consolidated report for a historical UTC date."""
        eligible = self.repository.get_eligible_cows(report_date)

        daily = {
            row.cow_id: row
            for row in self.repository.get_daily_milk_production(report_date)
        }

        latest = {
            row.cow_id: row
            for row in self.repository.get_latest_cow_weight(report_date)
        }

        rolling = {
            row.cow_id: row
            for row in self.repository.get_rolling_average_weight(report_date)
        }

        historical = {
            row.cow_id: row
            for row in self.repository.get_milk_historical_baseline(report_date)
        }

        eligible_ids = {cow.cow_id for cow in eligible}

        if not (
            eligible_ids
            == daily.keys()
            == latest.keys()
            == rolling.keys()
            == historical.keys()
        ):
            raise RuntimeError("Inconsistent cow population across reporting queries")

        reports = []

        for cow in eligible:
            cow_id = cow.cow_id

            milk = daily[cow_id]
            weight = latest[cow_id]
            average = rolling[cow_id]

            health = self.health_service.assess(
                report_date,
                milk,
                weight,
                average,
                historical[cow_id],
            )

            reports.append(
                CowDailyReport(
                    cow_id=cow_id,
                    cow_name=cow.cow_name,
                    daily_milk_liters=milk.daily_milk_liters,
                    milk_measurement_count=milk.milk_measurement_count,
                    average_milk_per_measurement=(milk.average_milk_per_measurement),
                    latest_weight_kg=weight.latest_weight_kg,
                    latest_weight_at=weight.latest_weight_at,
                    average_weight_30d_kg=average.average_weight_30d_kg,
                    weight_measurement_count_30d=(average.weight_measurement_count_30d),
                    weight_measurement_days_30d=(average.weight_measurement_days_30d),
                    health=health,
                )
            )

        cows = tuple(reports)

        return DailyReport(
            report_date=report_date,
            generated_at=datetime.now(UTC),
            summary=self._build_summary(cows),
            cows=cows,
        )
