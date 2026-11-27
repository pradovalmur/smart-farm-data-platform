"""Tests for daily reporting export formats."""

import csv
import json
from io import StringIO
from pathlib import Path

import pytest

from smart_farm.reporting.exporter import (
    ReportFormat,
    export_report,
    format_csv,
    format_json,
    format_metric,
    format_text,
    render_report,
    safe_csv_text,
)
from smart_farm.schemas.reporting import DailyReportResponse


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, "N/A"),
        (0.0, "0.00"),
        (1893.78, "1,893.78"),
    ],
)
def test_format_metric(
    value: float | None,
    expected: str,
) -> None:
    assert format_metric(value) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("Bella", "Bella"),
        ("=1+1", "'=1+1"),
        ("+1", "'+1"),
        ("-1", "'-1"),
        ("@formula", "'@formula"),
        ("  =1+1", "'  =1+1"),
        ("Bella, Farm", "Bella, Farm"),
    ],
)
def test_safe_csv_text(value: str, expected: str) -> None:
    assert safe_csv_text(value) == expected


def test_format_json(report: DailyReportResponse) -> None:
    payload = json.loads(format_json(report))

    assert payload == report.model_dump(mode="json")
    assert payload["cows"][0]["daily_milk_liters"] == 0.0
    assert payload["cows"][0]["latest_weight_kg"] is None


def test_format_csv(report: DailyReportResponse) -> None:
    rows = list(csv.DictReader(StringIO(format_csv(report))))

    assert len(rows) == 1

    row = rows[0]

    assert row["report_date"] == "2024-07-10"
    assert row["cow_name"] == "Bella"
    assert row["daily_milk_liters"] == "0.0"
    assert row["latest_weight_kg"] == ""
    assert row["health_status"] == "insufficient_data"
    assert row["data_quality_warning"] == "True"
    assert row["milk_coverage_drop_percentage"] == "75.0"


def test_csv_escapes_formula(report: DailyReportResponse) -> None:
    report.cows[0].cow_name = "=1+1"

    rows = list(csv.DictReader(StringIO(format_csv(report))))

    assert rows[0]["cow_name"] == "'=1+1"


def test_format_text(report: DailyReportResponse) -> None:
    result = format_text(report)

    assert "SMART FARM - DAILY HERD REPORT" in result
    assert "Reporting date: 2024-07-10" in result
    assert "Eligible cows: 1" in result
    assert "Milk production (L): 0.00" in result
    assert "Average weight (kg): N/A" in result
    assert "Cow: Bella" in result
    assert "Data quality warning: True" in result


@pytest.mark.parametrize(
    "report_format",
    ["json", "csv", "text"],
)
def test_render_report(
    report: DailyReportResponse,
    report_format: ReportFormat,
) -> None:
    result = render_report(report, report_format)

    assert result
    assert "Bella" in result


@pytest.mark.parametrize(
    ("report_format", "extension"),
    [
        ("json", "json"),
        ("csv", "csv"),
        ("text", "txt"),
    ],
)
def test_export_report(
    report: DailyReportResponse,
    report_format: ReportFormat,
    extension: str,
    tmp_path: Path,
) -> None:
    directory = tmp_path / "reports"

    destination = export_report(
        report,
        report_format,
        directory,
    )

    assert destination == directory / f"daily-report-2024-07-10.{extension}"
    assert destination.is_file()
    assert destination.read_text() == render_report(
        report,
        report_format,
    ).replace("\r\n", "\n")

    assert list(directory.iterdir()) == [destination]


def test_export_replaces_existing_file(
    report: DailyReportResponse,
    tmp_path: Path,
) -> None:
    first = export_report(report, "json", tmp_path)

    report.cows[0].cow_name = "Updated cow"

    second = export_report(report, "json", tmp_path)

    assert first == second
    assert "Updated cow" in second.read_text()
    assert len(list(tmp_path.iterdir())) == 1


def test_empty_csv_report(report: DailyReportResponse) -> None:
    report.cows = ()

    result = format_csv(report)

    assert len(result.splitlines()) == 1
    assert "cow_id" in result
