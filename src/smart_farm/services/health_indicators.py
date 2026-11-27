"""Health and data quality indicator evaluation."""

from datetime import date
from math import isclose

from smart_farm.core.config import ReportingSettings
from smart_farm.reporting.indicators import (
    CowHealthAssessment,
    IndicatorResult,
    IndicatorStatus,
    IndicatorType,
)
from smart_farm.reporting.periods import rolling_30_day_period
from smart_farm.reporting.results import (
    DailyMilkProduction,
    LatestCowWeight,
    MilkHistoricalBaseline,
    RollingAverageWeight,
)


class HealthIndicatorService:
    """Evaluate configurable analytical indicators."""

    def __init__(self, settings: ReportingSettings) -> None:
        self.settings = settings

    @staticmethod
    def _evaluate_reduction(
        *,
        indicator: IndicatorType,
        current: float | None,
        baseline: float | None,
        threshold: float,
        sufficient_history: bool,
    ) -> IndicatorResult:
        """Evaluate a relative reduction against a threshold."""
        if (
            not sufficient_history
            or current is None
            or baseline is None
            or baseline <= 0
        ):
            return IndicatorResult(
                indicator=indicator,
                status=IndicatorStatus.INSUFFICIENT_DATA,
                threshold_percentage=threshold,
                current_value=current,
                baseline_value=baseline,
                reduction_percentage=None,
            )

        reduction = (baseline - current) / baseline * 100

        exceeded = reduction >= threshold or isclose(
            reduction,
            threshold,
            rel_tol=1e-12,
            abs_tol=1e-12,
        )

        return IndicatorResult(
            indicator=indicator,
            status=(IndicatorStatus.ALERT if exceeded else IndicatorStatus.NO_ALERT),
            threshold_percentage=threshold,
            current_value=current,
            baseline_value=baseline,
            reduction_percentage=reduction,
        )

    def evaluate_weight_loss(
        self,
        report_date: date,
        latest: LatestCowWeight,
        rolling: RollingAverageWeight,
    ) -> IndicatorResult:
        """Evaluate potential weight loss."""
        period = rolling_30_day_period(report_date)

        sufficient_history = (
            rolling.weight_measurement_days_30d >= self.settings.weight_min_history_days
            and latest.latest_weight_at is not None
            and period.start <= latest.latest_weight_at < period.end
        )

        return self._evaluate_reduction(
            indicator=IndicatorType.WEIGHT_LOSS,
            current=latest.latest_weight_kg,
            baseline=rolling.average_weight_30d_kg,
            threshold=self.settings.weight_loss_threshold,
            sufficient_history=sufficient_history,
        )

    def evaluate_milk_production(
        self,
        daily: DailyMilkProduction,
        historical: MilkHistoricalBaseline,
    ) -> IndicatorResult:
        """Evaluate changes in recorded milk volume per measurement."""
        sufficient_history = (
            historical.milk_measurement_days_7d >= self.settings.milk_min_history_days
            and daily.milk_measurement_count > 0
        )

        return self._evaluate_reduction(
            indicator=IndicatorType.MILK_PRODUCTION_DROP,
            current=daily.average_milk_per_measurement,
            baseline=historical.average_milk_per_measurement_7d,
            threshold=self.settings.milk_production_drop_threshold,
            sufficient_history=sufficient_history,
        )

    def evaluate_milk_coverage(
        self,
        daily: DailyMilkProduction,
        historical: MilkHistoricalBaseline,
    ) -> IndicatorResult:
        """Evaluate changes in milk measurement availability."""
        sufficient_history = (
            historical.milk_measurement_days_7d >= self.settings.milk_min_history_days
        )

        return self._evaluate_reduction(
            indicator=IndicatorType.MILK_MEASUREMENT_COVERAGE_DROP,
            current=float(daily.milk_measurement_count),
            baseline=historical.average_daily_measurement_count_7d,
            threshold=self.settings.milk_coverage_drop_threshold,
            sufficient_history=sufficient_history,
        )

    def assess(
        self,
        report_date: date,
        daily: DailyMilkProduction,
        latest: LatestCowWeight,
        rolling: RollingAverageWeight,
        historical: MilkHistoricalBaseline,
    ) -> CowHealthAssessment:
        """Evaluate all indicators for an individual cow."""
        if not (daily.cow_id == latest.cow_id == rolling.cow_id == historical.cow_id):
            raise ValueError("Indicator inputs must belong to the same cow")

        return CowHealthAssessment(
            weight_loss=self.evaluate_weight_loss(report_date, latest, rolling),
            milk_production_drop=self.evaluate_milk_production(daily, historical),
            milk_measurement_coverage_drop=self.evaluate_milk_coverage(
                daily, historical
            ),
        )
