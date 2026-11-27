"""Shared validation for reporting dates."""

from datetime import date, timedelta

MIN_REPORT_DATE = date.min + timedelta(days=29)
MAX_REPORT_DATE = date.max - timedelta(days=1)


def validate_report_date(report_date: date) -> date:
    """Ensure all reporting intervals can be safely constructed."""
    if not MIN_REPORT_DATE <= report_date <= MAX_REPORT_DATE:
        raise ValueError(
            "Report date must be between "
            f"{MIN_REPORT_DATE.isoformat()} and "
            f"{MAX_REPORT_DATE.isoformat()}"
        )

    return report_date
