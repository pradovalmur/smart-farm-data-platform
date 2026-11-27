"""Command-line interface for daily analytical reports."""

import argparse
import logging
import re
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from pydantic import ValidationError
from pydantic_settings import SettingsError

from smart_farm.core.config import get_reporting_settings
from smart_farm.database.reporting import reporting_session
from smart_farm.reporting.exporter import (
    ReportFormat,
    export_report,
    render_report,
)
from smart_farm.reporting.validation import validate_report_date
from smart_farm.repositories.reporting import ReportingRepository
from smart_farm.schemas.reporting import DailyReportResponse
from smart_farm.services.health_indicators import HealthIndicatorService
from smart_farm.services.reporting import ReportingService

logger = logging.getLogger(__name__)

EXIT_SUCCESS = 0
EXIT_FAILURE = 1
EXIT_CONFIGURATION_ERROR = 2
EXIT_INTERRUPTED = 130


def parse_report_date(value: str) -> date:
    """Parse and validate a strict ISO reporting date."""
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value) is None:
        raise argparse.ArgumentTypeError("Report date must use YYYY-MM-DD format")

    try:
        return validate_report_date(date.fromisoformat(value))
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error)) from error


def default_report_date() -> date:
    """Return the previous UTC calendar date."""
    return datetime.now(UTC).date() - timedelta(days=1)


def build_parser() -> argparse.ArgumentParser:
    """Build the reporting command-line argument parser."""
    parser = argparse.ArgumentParser(
        prog="smart-farm-report",
        description="Generate consolidated Smart Farm daily reports.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
        allow_abbrev=False,
    )

    parser.add_argument(
        "--date",
        type=parse_report_date,
        default=default_report_date(),
        help="Reporting date in YYYY-MM-DD format",
    )

    parser.add_argument(
        "--format",
        choices=["json", "csv", "text"],
        default="text",
        help="Report output format",
    )

    parser.add_argument(
        "--output-dir",
        type=Path,
        help="Export directory; omit to write report to stdout",
    )

    parser.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        default="INFO",
        help="Application logging level",
    )

    return parser


def configure_logging(level: str) -> None:
    """Configure operational logs independently from report output."""
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(message)s",
    )


def generate_report(report_date: date) -> DailyReportResponse:
    """Generate a report using a consistent database snapshot."""
    selected_date = validate_report_date(report_date)

    with reporting_session() as session:
        service = ReportingService(
            repository=ReportingRepository(session),
            health_service=HealthIndicatorService(get_reporting_settings()),
        )

        report = service.generate_daily_report(selected_date)

    return DailyReportResponse.model_validate(report)


def execute(
    report_date: date,
    report_format: ReportFormat,
    output_dir: Path | None,
) -> int:
    """Generate and deliver the selected report."""
    logger.info(
        "Generating daily report: date=%s format=%s",
        report_date,
        report_format,
    )

    report = generate_report(report_date)

    if output_dir is None:
        print(render_report(report, report_format))
    else:
        destination = export_report(
            report,
            report_format,
            output_dir,
        )

        logger.info("Report exported: %s", destination)

    logger.info(
        "Report completed: cows=%d health_alerts=%d quality_warnings=%d",
        report.summary.eligible_cows,
        report.summary.health_alerts,
        report.summary.data_quality_warnings,
    )

    return EXIT_SUCCESS


def main(argv: list[str] | None = None) -> int:
    """Run the reporting CLI and return a process exit code."""
    arguments = build_parser().parse_args(argv)

    configure_logging(arguments.log_level)

    try:
        return execute(
            report_date=arguments.date,
            report_format=arguments.format,
            output_dir=arguments.output_dir,
        )
    except KeyboardInterrupt:
        logger.warning("Report generation interrupted")
        return EXIT_INTERRUPTED
    except (ValidationError, SettingsError):
        logger.error("Invalid reporting configuration or data")
        return EXIT_CONFIGURATION_ERROR
    except OSError:
        logger.error("Unable to write report")
        return EXIT_FAILURE
    except Exception:
        logger.error("Report generation failed")
        return EXIT_FAILURE
