"""Unit tests for reporting periods."""

from datetime import UTC, date, datetime, timedelta

import pytest

from smart_farm.reporting.periods import daily_period


def test_daily_period() -> None:
    period = daily_period(date(2024, 7, 10))

    assert period.start == datetime(2024, 7, 10, tzinfo=UTC)
    assert period.end == datetime(2024, 7, 11, tzinfo=UTC)


@pytest.mark.parametrize(
    ("report_date", "expected_end"),
    [
        (date(2024, 7, 31), date(2024, 8, 1)),
        (date(2024, 12, 31), date(2025, 1, 1)),
        (date(2024, 2, 28), date(2024, 2, 29)),
        (date(2024, 2, 29), date(2024, 3, 1)),
        (date(2023, 2, 28), date(2023, 3, 1)),
    ],
)
def test_daily_period_calendar_boundaries(
    report_date: date,
    expected_end: date,
) -> None:
    period = daily_period(report_date)

    assert period.start.date() == report_date
    assert period.end.date() == expected_end
    assert period.end - period.start == timedelta(days=1)


@pytest.mark.parametrize(
    "report_date",
    [
        date(2024, 3, 31),
        date(2024, 10, 27),
    ],
)
def test_daily_period_is_not_affected_by_dst(
    report_date: date,
) -> None:
    period = daily_period(report_date)

    assert period.start.tzinfo is UTC
    assert period.end.tzinfo is UTC
    assert period.end - period.start == timedelta(hours=24)
