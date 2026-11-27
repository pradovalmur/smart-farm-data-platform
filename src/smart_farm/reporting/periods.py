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
