"""Database operations for analytical reporting."""

from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from smart_farm.models import Cow, Measurement, Sensor
from smart_farm.reporting.periods import daily_period
from smart_farm.reporting.results import DailyMilkProduction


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
