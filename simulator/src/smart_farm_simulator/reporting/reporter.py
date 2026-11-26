"""Human-readable and JSON ingestion reports."""

import json
from pathlib import Path

from smart_farm_simulator.reporting.metrics import (
    IngestionReport,
    StageMetrics,
)


def format_stage(stage: StageMetrics) -> str:
    """Format ingestion stage metrics."""
    return "\n".join(
        [
            f"Dataset: {stage.dataset}",
            f"Expected: {stage.expected:,}",
            f"Processed: {stage.processed:,}",
            f"Created: {stage.created:,}",
            f"Existing: {stage.existing:,}",
            f"Accepted: {stage.accepted:,}",
            f"Rejected: {stage.rejected:,}",
            f"Operational failures: {stage.failed:,}",
            f"Conflicts: {stage.conflicts:,}",
            f"Missing references: {stage.not_found:,}",
            f"Serialization errors: {stage.serialization_errors:,}",
            f"Transport errors: {stage.transport_errors:,}",
            f"HTTP errors: {stage.http_errors:,}",
            f"Attempts: {stage.attempts:,}",
            f"Retries: {stage.retries:,}",
            f"Acceptance rate: {stage.acceptance_rate:.2f}%",
            f"Rejection rate: {stage.rejection_rate:.2f}%",
            f"Failure rate: {stage.failure_rate:.2f}%",
            f"Completion rate: {stage.completion_rate:.2f}%",
            f"Duration: {stage.duration_seconds:.3f}s",
            f"Throughput: {stage.throughput:.2f} records/s",
            f"Successful: {stage.is_successful}",
        ]
    )


def format_report(report: IngestionReport) -> str:
    """Format a consolidated execution report."""
    separator = "=" * 70

    lines = [
        separator,
        "SMART FARM - INGESTION REPORT",
        separator,
        f"Execution ID: {report.execution_id}",
        f"Status: {report.status.upper()}",
        f"Started at: {report.started_at.isoformat()}",
        f"Finished at: {report.finished_at.isoformat()}",
    ]

    for stage in report.stages:
        lines.extend(
            [
                separator,
                format_stage(stage),
            ]
        )

    if report.measurements is None:
        lines.extend(
            [
                separator,
                "Measurement ingestion skipped",
            ]
        )

    lines.extend(
        [
            separator,
            "EXECUTION SUMMARY",
            separator,
            f"Total processed: {report.total_processed:,}",
            f"Total accepted: {report.total_accepted:,}",
            f"Total rejected: {report.total_rejected:,}",
            f"Operational failures: {report.total_failed:,}",
            f"HTTP attempts: {report.total_attempts:,}",
            f"Retries: {report.total_retries:,}",
            f"Duration: {report.duration_seconds:.3f}s",
            f"Throughput: {report.throughput:.2f} records/s",
            f"Status: {report.status.upper()}",
            separator,
        ]
    )

    return "\n".join(lines)


def export_json(
    report: IngestionReport,
    destination: Path,
) -> Path:
    """Export a structured ingestion report as JSON."""
    destination.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    content = json.dumps(
        report.to_dict(),
        indent=2,
        allow_nan=False,
    )

    destination.write_text(
        content + "\n",
        encoding="utf-8",
    )

    return destination
