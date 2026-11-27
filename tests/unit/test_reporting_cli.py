"""Tests for the reporting command-line interface."""

import argparse
from datetime import UTC, date, datetime
from pathlib import Path
from unittest.mock import patch

import pytest
from pydantic import ValidationError
from pydantic_settings import SettingsError

from smart_farm.reporting.cli import (
    EXIT_CONFIGURATION_ERROR,
    EXIT_FAILURE,
    EXIT_INTERRUPTED,
    EXIT_SUCCESS,
    build_parser,
    default_report_date,
    execute,
    generate_report,
    main,
    parse_report_date,
)
from smart_farm.schemas.reporting import DailyReportResponse

REPORT_DATE = date(2024, 7, 10)


def test_parse_report_date() -> None:
    assert parse_report_date("2024-07-10") == REPORT_DATE


@pytest.mark.parametrize(
    "value",
    [
        "",
        "invalid",
        "2024-7-10",
        "2024-02-30",
        "0001-01-29",
        "9999-12-31",
        "2024-07-10T00:00:00Z",
    ],
)
def test_invalid_report_date(value: str) -> None:
    with pytest.raises(argparse.ArgumentTypeError):
        parse_report_date(value)


def test_default_report_date() -> None:
    with patch("smart_farm.reporting.cli.datetime") as clock:
        clock.now.return_value = datetime(2026, 11, 27, 12, tzinfo=UTC)

        assert default_report_date() == date(2026, 11, 26)


def test_parser_defaults() -> None:
    arguments = build_parser().parse_args([])

    assert arguments.date == default_report_date()
    assert arguments.format == "text"
    assert arguments.output_dir is None
    assert arguments.log_level == "INFO"


def test_parser_arguments(tmp_path: Path) -> None:
    arguments = build_parser().parse_args(
        [
            "--date",
            "2024-07-10",
            "--format",
            "csv",
            "--output-dir",
            str(tmp_path),
            "--log-level",
            "DEBUG",
        ]
    )

    assert arguments.date == REPORT_DATE
    assert arguments.format == "csv"
    assert arguments.output_dir == tmp_path
    assert arguments.log_level == "DEBUG"


def test_generate_report(report: DailyReportResponse) -> None:
    with (
        patch("smart_farm.reporting.cli.reporting_session") as session,
        patch("smart_farm.reporting.cli.ReportingRepository") as repository,
        patch("smart_farm.reporting.cli.HealthIndicatorService") as health,
        patch("smart_farm.reporting.cli.get_reporting_settings") as settings,
        patch("smart_farm.reporting.cli.ReportingService") as service,
    ):
        service.return_value.generate_daily_report.return_value = report

        result = generate_report(REPORT_DATE)

        assert result == report

        repository.assert_called_once_with(session.return_value.__enter__.return_value)

        health.assert_called_once_with(settings.return_value)

        service.return_value.generate_daily_report.assert_called_once_with(REPORT_DATE)

        session.return_value.__exit__.assert_called_once_with(None, None, None)


def test_execute_stdout(
    report: DailyReportResponse,
    capsys: pytest.CaptureFixture[str],
) -> None:
    with patch(
        "smart_farm.reporting.cli.generate_report",
        return_value=report,
    ):
        result = execute(REPORT_DATE, "json", None)

    assert result == EXIT_SUCCESS

    output = capsys.readouterr().out

    assert DailyReportResponse.model_validate_json(output) == report


def test_execute_export(
    report: DailyReportResponse,
    tmp_path: Path,
) -> None:
    with patch(
        "smart_farm.reporting.cli.generate_report",
        return_value=report,
    ):
        result = execute(REPORT_DATE, "csv", tmp_path)

    assert result == EXIT_SUCCESS
    assert (tmp_path / "daily-report-2024-07-10.csv").is_file()


def test_main_success() -> None:
    with patch(
        "smart_farm.reporting.cli.execute",
        return_value=EXIT_SUCCESS,
    ) as execution:
        result = main(["--date", "2024-07-10", "--format", "json"])

    assert result == EXIT_SUCCESS

    execution.assert_called_once_with(
        report_date=REPORT_DATE,
        report_format="json",
        output_dir=None,
    )


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (KeyboardInterrupt(), EXIT_INTERRUPTED),
        (OSError("Write failed"), EXIT_FAILURE),
        (RuntimeError("Database unavailable"), EXIT_FAILURE),
        (SettingsError("Invalid settings"), EXIT_CONFIGURATION_ERROR),
        (
            ValidationError.from_exception_data("Report", []),
            EXIT_CONFIGURATION_ERROR,
        ),
    ],
)
def test_main_errors(
    error: BaseException,
    expected: int,
) -> None:
    with patch(
        "smart_farm.reporting.cli.execute",
        side_effect=error,
    ):
        assert main(["--date", "2024-07-10"]) == expected


def test_main_invalid_argument() -> None:
    with pytest.raises(SystemExit) as error:
        main(["--date", "invalid"])

    assert error.value.code == EXIT_CONFIGURATION_ERROR
