"""Command-line interface for the Smart Farm simulator."""

import argparse
import asyncio
import logging
from pathlib import Path
from typing import TypedDict

import httpx
from pydantic import HttpUrl, ValidationError
from pydantic_settings import SettingsError

from smart_farm_simulator.config import SimulatorSettings
from smart_farm_simulator.datasets.reader import (
    DatasetReadError,
    ParquetDatasetReader,
)
from smart_farm_simulator.http.client import SmartFarmClient
from smart_farm_simulator.http.retry import RetryExecutor, RetryPolicy
from smart_farm_simulator.ingestion.measurements import (
    MeasurementIngestionService,
)
from smart_farm_simulator.ingestion.registration import (
    RegistrationService,
)
from smart_farm_simulator.reporting.execution import (
    run_reported_ingestion,
)
from smart_farm_simulator.reporting.reporter import (
    export_json,
    format_report,
)

logger = logging.getLogger(__name__)

EXIT_SUCCESS = 0
EXIT_FAILURE = 1
EXIT_CONFIGURATION_ERROR = 2
EXIT_INTERRUPTED = 130


class SettingsOverrides(TypedDict, total=False):
    """Settings explicitly overridden through CLI arguments."""

    api_base_url: HttpUrl
    data_dir: Path
    batch_size: int
    ingestion_concurrency: int


def positive_integer(value: str) -> int:
    """Parse a strictly positive integer."""
    try:
        number = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Value must be an integer") from exc

    if number < 1:
        raise argparse.ArgumentTypeError("Value must be greater than zero")

    return number


def non_negative_integer(value: str) -> int:
    """Parse a non-negative integer."""
    try:
        number = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Value must be an integer") from exc

    if number < 0:
        raise argparse.ArgumentTypeError("Value cannot be negative")

    return number


def build_parser() -> argparse.ArgumentParser:
    """Build the simulator argument parser."""
    parser = argparse.ArgumentParser(
        prog="smart-farm-simulator",
        description=("Ingest Smart Farm sensor datasets through the REST API."),
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
        allow_abbrev=False,
    )

    parser.add_argument(
        "--api-base-url",
        help="Smart Farm API base URL",
    )

    parser.add_argument(
        "--data-dir",
        type=Path,
        help="Directory containing Parquet datasets",
    )

    parser.add_argument(
        "--concurrency",
        type=positive_integer,
        help="Number of concurrent measurement workers",
    )

    parser.add_argument(
        "--batch-size",
        type=positive_integer,
        help="Parquet reader batch size",
    )

    parser.add_argument(
        "--limit",
        type=non_negative_integer,
        help="Maximum number of measurements to process",
    )

    parser.add_argument(
        "--progress-interval",
        type=positive_integer,
        default=10000,
        help="Progress reporting interval in records",
    )

    parser.add_argument(
        "--report-dir",
        type=Path,
        help="Directory for JSON execution reports",
    )

    parser.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        default="INFO",
        help="Application logging level",
    )

    return parser


def build_settings(
    arguments: argparse.Namespace,
) -> SimulatorSettings:
    """Apply explicit CLI overrides to simulator settings."""
    overrides: SettingsOverrides = {}

    if arguments.api_base_url is not None:
        overrides["api_base_url"] = HttpUrl(arguments.api_base_url)

    if arguments.data_dir is not None:
        overrides["data_dir"] = arguments.data_dir

    if arguments.concurrency is not None:
        overrides["ingestion_concurrency"] = arguments.concurrency

    if arguments.batch_size is not None:
        overrides["batch_size"] = arguments.batch_size

    return SimulatorSettings(**overrides)


def configure_logging(level: str) -> None:
    """Configure application and HTTP client logging."""
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)


async def execute(
    settings: SimulatorSettings,
    *,
    limit: int | None,
    progress_interval: int,
    report_dir: Path | None,
) -> int:
    """Execute the complete simulator ingestion workflow."""
    reader = ParquetDatasetReader(
        data_dir=settings.data_dir,
        batch_size=settings.batch_size,
    )

    retry_executor = RetryExecutor(RetryPolicy.from_settings(settings))

    logger.info(
        "Simulator configuration: data_dir=%s; concurrency=%d; batch_size=%d; limit=%s",
        settings.data_dir,
        settings.ingestion_concurrency,
        settings.batch_size,
        limit,
    )

    async with SmartFarmClient(settings) as client:
        logger.info("Checking Smart Farm API readiness")

        await client.check_readiness()

        logger.info("Smart Farm API is ready")

        registration = RegistrationService(
            reader=reader,
            client=client,
            retry_executor=retry_executor,
        )

        measurements = MeasurementIngestionService(
            reader=reader,
            client=client,
            retry_executor=retry_executor,
            concurrency=settings.ingestion_concurrency,
        )

        report = await run_reported_ingestion(
            reader,
            registration,
            measurements,
            limit=limit,
            progress_interval=progress_interval,
        )

    print(format_report(report))

    if report_dir is not None:
        destination = export_json(
            report,
            report_dir / f"ingestion-{report.execution_id}.json",
        )

        logger.info(
            "JSON report exported: %s",
            destination,
        )

    if report.is_successful:
        logger.info("Simulator execution completed successfully")
        return EXIT_SUCCESS

    logger.error("Simulator execution completed with failures")

    return EXIT_FAILURE


def main(argv: list[str] | None = None) -> int:
    """Run the simulator CLI and return a process exit code."""
    parser = build_parser()
    arguments = parser.parse_args(argv)

    configure_logging(arguments.log_level)

    try:
        settings = build_settings(arguments)

    except (ValidationError, SettingsError) as exc:
        logger.error(
            "Invalid simulator configuration: %s",
            exc,
        )

        return EXIT_CONFIGURATION_ERROR

    try:
        return asyncio.run(
            execute(
                settings,
                limit=arguments.limit,
                progress_interval=arguments.progress_interval,
                report_dir=arguments.report_dir,
            )
        )

    except KeyboardInterrupt:
        logger.warning("Simulator execution interrupted")

        return EXIT_INTERRUPTED

    except httpx.RequestError as exc:
        logger.error(
            "API communication failed: %s",
            exc,
        )
        logger.debug("Communication error details", exc_info=True)
        return EXIT_FAILURE

    except httpx.HTTPStatusError as exc:
        logger.error(
            "API returned unexpected HTTP status: %d",
            exc.response.status_code,
        )
        logger.debug("HTTP error details", exc_info=True)
        return EXIT_FAILURE

    except DatasetReadError as exc:
        logger.error("Dataset error: %s", exc)
        logger.debug("Dataset error details", exc_info=True)
        return EXIT_FAILURE

    except OSError as exc:
        logger.error("Filesystem error: %s", exc)
        logger.debug("Filesystem error details", exc_info=True)
        return EXIT_FAILURE

    except Exception:
        logger.exception("Unexpected simulator execution failure")

        return EXIT_FAILURE
