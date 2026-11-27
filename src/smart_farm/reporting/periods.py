"""UTC reporting periods."""

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta


@dataclass(frozen=True, slots=True)
class ReportingPeriod:
    """Represent a half-open UTC reporting interval."""

    start: datetime
    end: datetime


def daily_period(report_date: date) -> ReportingPeriod:
    """Return the UTC interval for a reporting date."""
    start = datetime.combine(report_date, time.min, tzinfo=UTC)

    return ReportingPeriod(
        start=start,
        end=start + timedelta(days=1),
    )


def rolling_30_day_period(report_date: date) -> ReportingPeriod:
    """Return a 30-day UTC interval including the reporting date."""
    period = daily_period(report_date)

    return ReportingPeriod(
        start=period.start - timedelta(days=29),
        end=period.end,
    )


def previous_7_day_period(report_date: date) -> ReportingPeriod:
    """Return the seven UTC calendar days before the reporting date."""
    period = daily_period(report_date)

    return ReportingPeriod(
        start=period.start - timedelta(days=7),
        end=period.start,
    )
