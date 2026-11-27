"""Measure reporting performance without modifying persisted data."""

import json
import os
import tracemalloc
from datetime import date
from math import ceil
from statistics import median
from time import perf_counter

from sqlalchemy import event

from smart_farm.core.config import get_reporting_settings
from smart_farm.database.engine import get_engine
from smart_farm.database.reporting import reporting_session
from smart_farm.reporting.validation import validate_report_date
from smart_farm.repositories.reporting import ReportingRepository
from smart_farm.schemas.reporting import DailyReportResponse
from smart_farm.services.health_indicators import HealthIndicatorService
from smart_farm.services.reporting import ReportingService


def generate(report_date: date) -> DailyReportResponse:
    with reporting_session() as session:
        service = ReportingService(
            ReportingRepository(session),
            HealthIndicatorService(get_reporting_settings()),
        )

        report = service.generate_daily_report(report_date)

    return DailyReportResponse.model_validate(report)


def main() -> None:
    report_date = validate_report_date(
        date.fromisoformat(os.environ.get("REPORT_DATE", "2024-07-10"))
    )

    iterations = int(os.environ.get("REPORT_ITERATIONS", "30"))

    if iterations < 1:
        raise ValueError("Iterations must be positive")

    engine = get_engine()
    query_counts: list[int] = []
    timings: list[float] = []
    serialization_timings: list[float] = []
    statements: list[str] = []

    def capture_sql(*args: object) -> None:
        statements.append(str(args[2]))

    # Warm up connections and SQLAlchemy statement compilation.
    for _ in range(3):
        generate(report_date)

    event.listen(engine, "before_cursor_execute", capture_sql)

    try:
        for _ in range(iterations):
            statements.clear()

            started = perf_counter()
            report = generate(report_date)
            timings.append((perf_counter() - started) * 1000)

            query_counts.append(len(statements))

            started = perf_counter()
            report.model_dump_json()
            serialization_timings.append((perf_counter() - started) * 1000)
    finally:
        event.remove(engine, "before_cursor_execute", capture_sql)

    if set(query_counts) != {6}:
        raise RuntimeError(f"Unexpected SQL command count: {query_counts}")

    # Measure memory separately to avoid distorting timing samples.
    tracemalloc.start()

    try:
        report = generate(report_date)
        payload = report.model_dump_json()
        _, peak_memory = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    ordered = sorted(timings)

    result = {
        "report_date": report_date.isoformat(),
        "iterations": iterations,
        "warmup_iterations": 3,
        "eligible_cows": report.summary.eligible_cows,
        "analytical_queries": 5,
        "total_sql_commands": 6,
        "generation_ms": {
            "min": round(min(timings), 3),
            "median": round(median(timings), 3),
            "p95": round(ordered[ceil(iterations * 0.95) - 1], 3),
            "max": round(max(timings), 3),
        },
        "serialization_median_ms": round(median(serialization_timings), 3),
        "python_peak_allocated_kib": round(peak_memory / 1024, 2),
        "json_payload_bytes": len(payload.encode("utf-8")),
        "summary": report.summary.model_dump(mode="json"),
    }

    print(json.dumps(result, indent=2))


main()
