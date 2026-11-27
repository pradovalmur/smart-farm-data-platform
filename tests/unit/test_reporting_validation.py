"""Tests for reporting date validation."""

from datetime import date

import pytest

from smart_farm.reporting.validation import (
    MAX_REPORT_DATE,
    MIN_REPORT_DATE,
    validate_report_date,
)


@pytest.mark.parametrize(
    "report_date",
    [
        MIN_REPORT_DATE,
        date(1900, 1, 1),
        date(2024, 7, 10),
        date(2030, 1, 1),
        MAX_REPORT_DATE,
    ],
)
def test_valid_report_date(report_date: date) -> None:
    assert validate_report_date(report_date) == report_date


@pytest.mark.parametrize(
    "report_date",
    [
        date.min,
        date(1, 1, 29),
        date.max,
    ],
)
def test_invalid_report_date(report_date: date) -> None:
    with pytest.raises(ValueError, match="Report date must be between"):
        validate_report_date(report_date)
