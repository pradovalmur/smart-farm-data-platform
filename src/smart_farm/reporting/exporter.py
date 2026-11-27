"""Export consolidated reports in JSON, CSV and text formats."""

import csv
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

from smart_farm.schemas.reporting import DailyReportResponse

ReportFormat = Literal["json", "csv", "text"]

FILE_EXTENSIONS: dict[ReportFormat, str] = {
    "json": "json",
    "csv": "csv",
    "text": "txt",
}


def format_metric(value: float | None) -> str:
    """Format an analytical value without replacing missing data."""
    return "N/A" if value is None else f"{value:,.2f}"


def safe_csv_text(value: str) -> str:
    """Prevent spreadsheet formula interpretation of text fields."""
    if value.lstrip().startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value

    return value


def format_json(report: DailyReportResponse) -> str:
    """Serialize a complete report using the API response contract."""
    return report.model_dump_json(indent=2)


def format_csv(report: DailyReportResponse) -> str:
    """Serialize individual cow results as a flat CSV report."""
    output = StringIO(newline="")
    writer = csv.writer(output)

    writer.writerow(
        [
            "report_date",
            "cow_id",
            "cow_name",
            "daily_milk_liters",
            "milk_measurement_count",
            "average_milk_per_measurement",
            "latest_weight_kg",
            "latest_weight_at",
            "average_weight_30d_kg",
            "weight_measurement_count_30d",
            "weight_measurement_days_30d",
            "health_status",
            "weight_loss_status",
            "weight_loss_percentage",
            "milk_production_drop_status",
            "milk_production_drop_percentage",
            "data_quality_warning",
            "milk_coverage_status",
            "milk_coverage_drop_percentage",
        ]
    )

    for cow in report.cows:
        writer.writerow(
            [
                report.report_date.isoformat(),
                str(cow.cow_id),
                safe_csv_text(cow.cow_name),
                cow.daily_milk_liters,
                cow.milk_measurement_count,
                cow.average_milk_per_measurement,
                cow.latest_weight_kg,
                cow.latest_weight_at,
                cow.average_weight_30d_kg,
                cow.weight_measurement_count_30d,
                cow.weight_measurement_days_30d,
                cow.health.health_status.value,
                cow.health.weight_loss.status.value,
                cow.health.weight_loss.reduction_percentage,
                cow.health.milk_production_drop.status.value,
                cow.health.milk_production_drop.reduction_percentage,
                cow.health.has_data_quality_warning,
                cow.health.milk_measurement_coverage_drop.status.value,
                cow.health.milk_measurement_coverage_drop.reduction_percentage,
            ]
        )

    return output.getvalue()


def format_text(report: DailyReportResponse) -> str:
    """Produce a human-readable daily herd report."""
    summary = report.summary

    lines = [
        "SMART FARM - DAILY HERD REPORT",
        "=" * 70,
        f"Reporting date: {report.report_date}",
        f"Generated at: {report.generated_at.isoformat()}",
        "",
        "HERD SUMMARY",
        "-" * 70,
        f"Eligible cows: {summary.eligible_cows}",
        f"Cows with milk data: {summary.cows_with_milk_data}",
        f"Cows with weight data: {summary.cows_with_weight_data}",
        f"Cows with rolling weight: {summary.cows_with_rolling_weight_data}",
        f"Milk production (L): {format_metric(summary.total_daily_milk_liters)}",
        f"Milk measurements: {summary.total_milk_measurements}",
        f"Average weight (kg): {format_metric(summary.average_latest_weight_kg)}",
        f"Health alerts: {summary.health_alerts}",
        f"No health alerts: {summary.no_health_alerts}",
        f"Insufficient health data: {summary.insufficient_health_data}",
        f"Data quality warnings: {summary.data_quality_warnings}",
        "",
        "INDIVIDUAL COW REPORTS",
        "-" * 70,
    ]

    for cow in report.cows:
        lines.extend(
            [
                f"Cow: {cow.cow_name} ({cow.cow_id})",
                f"  Daily milk (L): {format_metric(cow.daily_milk_liters)}",
                f"  Milk measurements: {cow.milk_measurement_count}",
                f"  Latest weight (kg): {format_metric(cow.latest_weight_kg)}",
                f"  30-day weight (kg): {format_metric(cow.average_weight_30d_kg)}",
                f"  Health status: {cow.health.health_status.value}",
                f"  Weight loss: {cow.health.weight_loss.status.value}",
                f"  Milk drop: {cow.health.milk_production_drop.status.value}",
                f"  Data quality warning: {cow.health.has_data_quality_warning}",
                "",
            ]
        )

    lines.extend(
        [
            "=" * 70,
            "Health indicators are heuristics, not veterinary diagnoses.",
            "Missing observations are not equivalent to zero production.",
        ]
    )

    return "\n".join(lines)


def render_report(
    report: DailyReportResponse,
    report_format: ReportFormat,
) -> str:
    """Render a report using the selected output format."""
    if report_format == "json":
        return format_json(report)

    if report_format == "csv":
        return format_csv(report)

    return format_text(report)


def export_report(
    report: DailyReportResponse,
    report_format: ReportFormat,
    output_dir: Path,
) -> Path:
    """Atomically persist a report in the selected directory."""
    output_dir.mkdir(parents=True, exist_ok=True)

    extension = FILE_EXTENSIONS[report_format]
    filename = f"daily-report-{report.report_date}.{extension}"
    destination = output_dir / filename

    content = render_report(report, report_format)

    with TemporaryDirectory(
        prefix=".report-",
        dir=output_dir,
    ) as temporary_dir:
        temporary_file = Path(temporary_dir) / filename

        temporary_file.write_text(content, encoding="utf-8")

        temporary_file.replace(destination)

    return destination
