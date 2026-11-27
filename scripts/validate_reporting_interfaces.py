"""Validate reporting interfaces against PostgreSQL."""

import csv
import subprocess
import sys
from datetime import UTC, date, datetime
from http.client import HTTPConnection
from io import StringIO
from pathlib import Path
from uuid import uuid4

from sqlalchemy import delete

from smart_farm.database.session import get_session_factory
from smart_farm.models import Cow, Measurement, Sensor
from smart_farm.schemas.reporting import DailyReportResponse


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def request(path: str) -> tuple[int, str]:
    connection = HTTPConnection("127.0.0.1", 8000, timeout=30)

    try:
        connection.request("GET", path)
        response = connection.getresponse()

        return response.status, response.read().decode("utf-8")
    finally:
        connection.close()


def run_cli(report_format: str) -> str:
    executable = Path(sys.executable).with_name("smart-farm-report")

    # Execute the installed application with controlled arguments.
    result = subprocess.run(  # noqa: S603
        [
            str(executable),
            "--date",
            "2024-07-10",
            "--format",
            report_format,
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )

    return result.stdout


def main() -> None:
    cow_id = uuid4()
    sensor_id = uuid4()
    cow_name = f"Reporting interface {cow_id}"

    factory = get_session_factory()

    try:
        with factory.begin() as session:
            session.add_all(
                [
                    Cow(
                        id=cow_id,
                        name=cow_name,
                        birthdate=date(2000, 1, 1),
                    ),
                    Sensor(id=sensor_id, unit="L"),
                ]
            )

            session.flush()

            session.add(
                Measurement(
                    cow_id=cow_id,
                    sensor_id=sensor_id,
                    measured_at=datetime(2024, 7, 10, tzinfo=UTC),
                    value=0.0,
                )
            )

        status, body = request("/reports/daily?date=2024-07-10")

        require(status == 200, "Reporting API request failed")

        api_report = DailyReportResponse.model_validate_json(body)

        cow = next(item for item in api_report.cows if item.cow_id == cow_id)

        require(cow.daily_milk_liters == 0.0, "API lost recorded zero")
        require(cow.latest_weight_kg is None, "API lost missing weight")
        require(cow.milk_measurement_count == 1, "Incorrect milk count")

        print("[OK] REST API reporting contract")

        status, html = request("/dashboard?date=2024-07-10")

        require(status == 200, "Dashboard request failed")
        require(cow_name in html, "Synthetic cow missing from dashboard")
        require(
            html.count('class="cow-row"') == len(api_report.cows),
            "Dashboard population differs from API",
        )
        require(
            html.count('data-health="alert"') == api_report.summary.health_alerts,
            "Dashboard alert count differs from API",
        )
        require(
            html.count('data-quality="true"')
            == api_report.summary.data_quality_warnings,
            "Dashboard quality warning count differs from API",
        )

        print("[OK] Dashboard reporting consistency")

        for path in [
            "/static/dashboard.css",
            "/static/dashboard.js",
        ]:
            status, content = request(path)

            require(status == 200, f"Static asset unavailable: {path}")
            require(bool(content), f"Empty static asset: {path}")

        print("[OK] Dashboard static assets")

        cli_report = DailyReportResponse.model_validate_json(run_cli("json"))

        require(
            cli_report.summary == api_report.summary,
            "CLI summary differs from API",
        )
        require(
            cli_report.cows == api_report.cows,
            "CLI individual reports differ from API",
        )

        print("[OK] CLI JSON and API analytical consistency")

        rows = list(csv.DictReader(StringIO(run_cli("csv"))))
        indexed = {row["cow_id"]: row for row in rows}

        require(
            len(rows) == len(api_report.cows) == len(indexed),
            "CSV population mismatch",
        )

        for item in api_report.cows:
            row = indexed[str(item.cow_id)]

            expected_milk = (
                "" if item.daily_milk_liters is None else str(item.daily_milk_liters)
            )

            require(
                row["daily_milk_liters"] == expected_milk,
                "CSV milk value mismatch",
            )
            require(
                row["health_status"] == item.health.health_status.value,
                "CSV health status mismatch",
            )

        require(
            indexed[str(cow_id)]["latest_weight_kg"] == "",
            "CSV missing value mismatch",
        )

        print("[OK] CLI CSV export consistency")

        report_text = run_cli("text")

        require(cow_name in report_text, "Cow missing from text export")
        require(
            f"Eligible cows: {len(api_report.cows)}" in report_text,
            "Text report population mismatch",
        )
        require(
            "Daily milk (L): 0.00" in report_text,
            "Text report lost recorded zero",
        )

        print("[OK] CLI text export")

        for path in ["/reports/daily", "/dashboard"]:
            status, _ = request(f"{path}?date=2024-02-30")

            require(status == 422, f"Invalid date accepted: {path}")

        print("[OK] Invalid date handling")

        status, body = request("/reports/daily?date=1900-01-01")

        require(status == 200, "Historical report failed")

        historical = DailyReportResponse.model_validate_json(body)

        require(
            all(item.cow_id != cow_id for item in historical.cows),
            "Cow included before its birthdate",
        )

        print("[OK] Historical reporting")

    finally:
        with factory.begin() as session:
            session.execute(delete(Measurement).where(Measurement.cow_id == cow_id))
            session.execute(delete(Cow).where(Cow.id == cow_id))
            session.execute(delete(Sensor).where(Sensor.id == sensor_id))

        print("[OK] Synthetic interface dataset removed")

    print("[OK] Reporting interface integration tests passed")


main()
