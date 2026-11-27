"""Database operations for analytical reporting."""

from datetime import date

from sqlalchemy import Date, cast, func, select, true
from sqlalchemy.orm import Session

from smart_farm.models import Cow, Measurement, Sensor
from smart_farm.reporting.periods import (
    daily_period,
    previous_7_day_period,
    rolling_30_day_period,
)
from smart_farm.reporting.results import (
    DailyMilkProduction,
    EligibleCow,
    LatestCowWeight,
    MilkHistoricalBaseline,
    RollingAverageWeight,
)


class ReportingRepository:
    """Retrieve analytical results from PostgreSQL."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def get_daily_milk_production(
        self,
        report_date: date,
    ) -> list[DailyMilkProduction]:
        """Aggregate recorded daily milk production per eligible cow."""
        period = daily_period(report_date)

        milk_aggregation = (
            select(
                Measurement.cow_id.label("cow_id"),
                func.sum(Measurement.value).label("daily_milk_liters"),
                func.count(Measurement.id).label("milk_measurement_count"),
                func.avg(Measurement.value).label("average_milk_per_measurement"),
            )
            .join(Sensor, Sensor.id == Measurement.sensor_id)
            .where(
                Sensor.unit == "L",
                Measurement.measured_at >= period.start,
                Measurement.measured_at < period.end,
            )
            .group_by(Measurement.cow_id)
            .subquery("milk_aggregation")
        )

        statement = (
            select(
                Cow.id,
                milk_aggregation.c.daily_milk_liters,
                func.coalesce(
                    milk_aggregation.c.milk_measurement_count,
                    0,
                ),
                milk_aggregation.c.average_milk_per_measurement,
            )
            .select_from(Cow)
            .outerjoin(
                milk_aggregation,
                milk_aggregation.c.cow_id == Cow.id,
            )
            .where(Cow.birthdate <= report_date)
            .order_by(Cow.id)
        )

        return [
            DailyMilkProduction(
                cow_id=cow_id,
                daily_milk_liters=total,
                milk_measurement_count=count,
                average_milk_per_measurement=average,
            )
            for cow_id, total, count, average in self.session.execute(statement)
        ]

    def get_latest_cow_weight(
        self,
        report_date: date,
    ) -> list[LatestCowWeight]:
        """Retrieve the latest valid weight per eligible cow."""
        period = daily_period(report_date)

        latest_weight = (
            select(
                Measurement.value.label("latest_weight_kg"),
                Measurement.measured_at.label("latest_weight_at"),
            )
            .select_from(Measurement)
            .join(Sensor, Sensor.id == Measurement.sensor_id)
            .where(
                Measurement.cow_id == Cow.id,
                Sensor.unit == "kg",
                Measurement.value > 0,
                Measurement.measured_at < period.end,
            )
            .correlate(Cow)
            .order_by(
                Measurement.measured_at.desc(),
                Measurement.id.desc(),
            )
            .limit(1)
            .lateral("latest_weight")
        )

        statement = (
            select(
                Cow.id,
                latest_weight.c.latest_weight_kg,
                latest_weight.c.latest_weight_at,
            )
            .select_from(Cow)
            .outerjoin(latest_weight, true())
            .where(Cow.birthdate <= report_date)
            .order_by(Cow.id)
        )

        return [
            LatestCowWeight(
                cow_id=cow_id,
                latest_weight_kg=weight,
                latest_weight_at=measured_at,
            )
            for cow_id, weight, measured_at in self.session.execute(statement)
        ]

    def get_rolling_average_weight(
        self,
        report_date: date,
    ) -> list[RollingAverageWeight]:
        """Aggregate valid weight measurements over 30 calendar days."""
        period = rolling_30_day_period(report_date)

        measurement_date = cast(
            func.timezone("UTC", Measurement.measured_at),
            Date,
        )

        weight_aggregation = (
            select(
                Measurement.cow_id.label("cow_id"),
                func.avg(Measurement.value).label("average_weight_30d_kg"),
                func.count(Measurement.id).label("weight_measurement_count_30d"),
                func.count(measurement_date.distinct()).label(
                    "weight_measurement_days_30d"
                ),
            )
            .select_from(Measurement)
            .join(Sensor, Sensor.id == Measurement.sensor_id)
            .where(
                Sensor.unit == "kg",
                Measurement.value > 0,
                Measurement.measured_at >= period.start,
                Measurement.measured_at < period.end,
            )
            .group_by(Measurement.cow_id)
            .subquery("weight_aggregation")
        )

        statement = (
            select(
                Cow.id,
                weight_aggregation.c.average_weight_30d_kg,
                func.coalesce(
                    weight_aggregation.c.weight_measurement_count_30d,
                    0,
                ),
                func.coalesce(
                    weight_aggregation.c.weight_measurement_days_30d,
                    0,
                ),
            )
            .select_from(Cow)
            .outerjoin(
                weight_aggregation,
                weight_aggregation.c.cow_id == Cow.id,
            )
            .where(Cow.birthdate <= report_date)
            .order_by(Cow.id)
        )

        return [
            RollingAverageWeight(
                cow_id=cow_id,
                average_weight_30d_kg=average,
                weight_measurement_count_30d=count,
                weight_measurement_days_30d=days,
            )
            for cow_id, average, count, days in self.session.execute(statement)
        ]

    def get_milk_historical_baseline(
        self,
        report_date: date,
    ) -> list[MilkHistoricalBaseline]:
        """Aggregate daily milk statistics over the previous seven days."""
        period = previous_7_day_period(report_date)

        measurement_date = cast(
            func.timezone("UTC", Measurement.measured_at),
            Date,
        )

        daily_milk = (
            select(
                Measurement.cow_id.label("cow_id"),
                measurement_date.label("measurement_date"),
                func.avg(Measurement.value).label("daily_mean"),
                func.count(Measurement.id).label("daily_count"),
            )
            .select_from(Measurement)
            .join(Sensor, Sensor.id == Measurement.sensor_id)
            .where(
                Sensor.unit == "L",
                Measurement.measured_at >= period.start,
                Measurement.measured_at < period.end,
            )
            .group_by(
                Measurement.cow_id,
                measurement_date,
            )
            .subquery("daily_milk")
        )

        baseline = (
            select(
                daily_milk.c.cow_id,
                func.avg(daily_milk.c.daily_mean).label(
                    "average_milk_per_measurement_7d"
                ),
                func.avg(daily_milk.c.daily_count).label(
                    "average_daily_measurement_count_7d"
                ),
                func.count().label("milk_measurement_days_7d"),
            )
            .group_by(daily_milk.c.cow_id)
            .subquery("milk_baseline")
        )

        statement = (
            select(
                Cow.id,
                baseline.c.average_milk_per_measurement_7d,
                baseline.c.average_daily_measurement_count_7d,
                func.coalesce(
                    baseline.c.milk_measurement_days_7d,
                    0,
                ),
            )
            .select_from(Cow)
            .outerjoin(
                baseline,
                baseline.c.cow_id == Cow.id,
            )
            .where(Cow.birthdate <= report_date)
            .order_by(Cow.id)
        )

        return [
            MilkHistoricalBaseline(
                cow_id=cow_id,
                average_milk_per_measurement_7d=(
                    float(milk_average) if milk_average is not None else None
                ),
                average_daily_measurement_count_7d=(
                    float(count_average) if count_average is not None else None
                ),
                milk_measurement_days_7d=days,
            )
            for cow_id, milk_average, count_average, days in self.session.execute(
                statement
            )
        ]

    def get_eligible_cows(
        self,
        report_date: date,
    ) -> list[EligibleCow]:
        """Retrieve cows eligible for the selected reporting date."""
        statement = (
            select(Cow.id, Cow.name)
            .where(Cow.birthdate <= report_date)
            .order_by(Cow.id)
        )

        return [
            EligibleCow(
                cow_id=cow_id,
                cow_name=cow_name,
            )
            for cow_id, cow_name in self.session.execute(statement)
        ]
