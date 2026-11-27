"""Unit tests for reporting REST API endpoints."""

from collections.abc import AsyncIterator, Iterator
from dataclasses import replace
from datetime import UTC, date, datetime
from unittest.mock import MagicMock, patch
from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.exc import InterfaceError, OperationalError, TimeoutError
from sqlalchemy.orm import Session

from smart_farm.api.main import app
from smart_farm.reporting.indicators import (
    CowHealthAssessment,
    IndicatorResult,
    IndicatorStatus,
    IndicatorType,
)
from smart_farm.reporting.report import (
    CowDailyReport,
    DailyReport,
    DailyReportSummary,
)

REPORT_DATE = date(2024, 7, 10)
GENERATED_AT = datetime(2026, 11, 27, 10, tzinfo=UTC)
MEASURED_AT = datetime(2024, 7, 10, 12, tzinfo=UTC)
COW_ID = UUID("00000000-0000-0000-0000-000000000001")

ENDPOINT = "/reports/daily"


@pytest.fixture
def report() -> DailyReport:
    health = CowHealthAssessment(
        weight_loss=IndicatorResult(
            indicator=IndicatorType.WEIGHT_LOSS,
            status=IndicatorStatus.ALERT,
            threshold_percentage=5.0,
            current_value=500.0,
            baseline_value=550.0,
            reduction_percentage=9.090909,
        ),
        milk_production_drop=IndicatorResult(
            indicator=IndicatorType.MILK_PRODUCTION_DROP,
            status=IndicatorStatus.NO_ALERT,
            threshold_percentage=20.0,
            current_value=5.0,
            baseline_value=5.0,
            reduction_percentage=0.0,
        ),
        milk_measurement_coverage_drop=IndicatorResult(
            indicator=IndicatorType.MILK_MEASUREMENT_COVERAGE_DROP,
            status=IndicatorStatus.ALERT,
            threshold_percentage=30.0,
            current_value=2.0,
            baseline_value=4.0,
            reduction_percentage=50.0,
        ),
    )

    cow = CowDailyReport(
        cow_id=COW_ID,
        cow_name="Bella",
        daily_milk_liters=10.0,
        milk_measurement_count=2,
        average_milk_per_measurement=5.0,
        latest_weight_kg=500.0,
        latest_weight_at=MEASURED_AT,
        average_weight_30d_kg=550.0,
        weight_measurement_count_30d=90,
        weight_measurement_days_30d=30,
        health=health,
    )

    summary = DailyReportSummary(
        eligible_cows=1,
        cows_with_milk_data=1,
        cows_with_weight_data=1,
        cows_with_rolling_weight_data=1,
        total_daily_milk_liters=10.0,
        total_milk_measurements=2,
        average_latest_weight_kg=500.0,
        health_alerts=1,
        no_health_alerts=0,
        insufficient_health_data=0,
        data_quality_warnings=1,
    )

    return DailyReport(
        report_date=REPORT_DATE,
        generated_at=GENERATED_AT,
        summary=summary,
        cows=(cow,),
    )


@pytest.fixture
def session_context() -> Iterator[MagicMock]:
    with patch("smart_farm.api.routers.reporting.reporting_session") as context:
        context.return_value.__enter__.return_value = MagicMock(spec=Session)

        yield context


@pytest.fixture
def reporting_service(
    report: DailyReport,
    session_context: MagicMock,
) -> Iterator[MagicMock]:
    with (
        patch("smart_farm.api.routers.reporting.ReportingService") as service,
        patch("smart_farm.api.routers.reporting.get_reporting_settings"),
    ):
        service.return_value.generate_daily_report.return_value = report

        yield service.return_value


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    async with AsyncClient(
        transport=ASGITransport(
            app=app,
            raise_app_exceptions=False,
        ),
        base_url="http://test",
    ) as http_client:
        yield http_client


async def test_daily_report(
    client: AsyncClient,
    reporting_service: MagicMock,
    session_context: MagicMock,
) -> None:
    response = await client.get(
        ENDPOINT,
        params={"date": "2024-07-10"},
    )

    assert response.status_code == 200

    payload = response.json()

    assert payload["report_date"] == "2024-07-10"
    assert payload["generated_at"] == "2026-11-27T10:00:00Z"

    assert payload["summary"] == {
        "eligible_cows": 1,
        "cows_with_milk_data": 1,
        "cows_with_weight_data": 1,
        "cows_with_rolling_weight_data": 1,
        "total_daily_milk_liters": 10.0,
        "total_milk_measurements": 2,
        "average_latest_weight_kg": 500.0,
        "health_alerts": 1,
        "no_health_alerts": 0,
        "insufficient_health_data": 0,
        "data_quality_warnings": 1,
    }

    assert len(payload["cows"]) == 1

    cow = payload["cows"][0]

    assert cow["cow_id"] == str(COW_ID)
    assert cow["cow_name"] == "Bella"
    assert cow["daily_milk_liters"] == 10.0
    assert cow["milk_measurement_count"] == 2
    assert cow["average_milk_per_measurement"] == 5.0
    assert cow["latest_weight_kg"] == 500.0
    assert cow["latest_weight_at"] == "2024-07-10T12:00:00Z"
    assert cow["average_weight_30d_kg"] == 550.0
    assert cow["weight_measurement_count_30d"] == 90
    assert cow["weight_measurement_days_30d"] == 30

    health = cow["health"]

    assert health["health_status"] == "alert"
    assert health["has_data_quality_warning"] is True

    assert health["weight_loss"] == {
        "indicator": "weight_loss",
        "status": "alert",
        "threshold_percentage": 5.0,
        "current_value": 500.0,
        "baseline_value": 550.0,
        "reduction_percentage": 9.090909,
    }

    assert health["milk_production_drop"]["status"] == "no_alert"
    assert health["milk_measurement_coverage_drop"]["status"] == "alert"

    reporting_service.generate_daily_report.assert_called_once_with(REPORT_DATE)

    session_context.assert_called_once()

    session_context.return_value.__exit__.assert_called_once_with(None, None, None)


async def test_empty_report(
    client: AsyncClient,
    reporting_service: MagicMock,
    report: DailyReport,
) -> None:
    reporting_service.generate_daily_report.return_value = replace(
        report,
        report_date=date(1900, 1, 1),
        cows=(),
        summary=DailyReportSummary(
            eligible_cows=0,
            cows_with_milk_data=0,
            cows_with_weight_data=0,
            cows_with_rolling_weight_data=0,
            total_daily_milk_liters=None,
            total_milk_measurements=0,
            average_latest_weight_kg=None,
            health_alerts=0,
            no_health_alerts=0,
            insufficient_health_data=0,
            data_quality_warnings=0,
        ),
    )

    response = await client.get(
        ENDPOINT,
        params={"date": "1900-01-01"},
    )

    assert response.status_code == 200

    payload = response.json()

    assert payload["cows"] == []
    assert payload["summary"]["eligible_cows"] == 0
    assert payload["summary"]["total_daily_milk_liters"] is None
    assert payload["summary"]["average_latest_weight_kg"] is None


async def test_report_with_missing_data(
    client: AsyncClient,
    reporting_service: MagicMock,
    report: DailyReport,
) -> None:
    original = report.cows[0]

    health = CowHealthAssessment(
        weight_loss=IndicatorResult(
            IndicatorType.WEIGHT_LOSS,
            IndicatorStatus.INSUFFICIENT_DATA,
            5.0,
            None,
            None,
            None,
        ),
        milk_production_drop=IndicatorResult(
            IndicatorType.MILK_PRODUCTION_DROP,
            IndicatorStatus.INSUFFICIENT_DATA,
            20.0,
            None,
            None,
            None,
        ),
        milk_measurement_coverage_drop=IndicatorResult(
            IndicatorType.MILK_MEASUREMENT_COVERAGE_DROP,
            IndicatorStatus.INSUFFICIENT_DATA,
            30.0,
            0.0,
            None,
            None,
        ),
    )

    cow = replace(
        original,
        daily_milk_liters=None,
        milk_measurement_count=0,
        average_milk_per_measurement=None,
        latest_weight_kg=None,
        latest_weight_at=None,
        average_weight_30d_kg=None,
        weight_measurement_count_30d=0,
        weight_measurement_days_30d=0,
        health=health,
    )

    summary = DailyReportSummary(
        eligible_cows=1,
        cows_with_milk_data=0,
        cows_with_weight_data=0,
        cows_with_rolling_weight_data=0,
        total_daily_milk_liters=None,
        total_milk_measurements=0,
        average_latest_weight_kg=None,
        health_alerts=0,
        no_health_alerts=0,
        insufficient_health_data=1,
        data_quality_warnings=0,
    )

    reporting_service.generate_daily_report.return_value = replace(
        report,
        cows=(cow,),
        summary=summary,
    )

    response = await client.get(
        ENDPOINT,
        params={"date": "2024-07-10"},
    )

    assert response.status_code == 200

    cow_payload = response.json()["cows"][0]

    assert cow_payload["daily_milk_liters"] is None
    assert cow_payload["latest_weight_kg"] is None
    assert cow_payload["latest_weight_at"] is None
    assert cow_payload["average_weight_30d_kg"] is None
    assert cow_payload["milk_measurement_count"] == 0

    health_payload = cow_payload["health"]

    assert health_payload["health_status"] == "insufficient_data"
    assert health_payload["has_data_quality_warning"] is False
    assert health_payload["weight_loss"]["reduction_percentage"] is None


async def test_missing_report_date(
    client: AsyncClient,
    session_context: MagicMock,
) -> None:
    response = await client.get(ENDPOINT)

    assert response.status_code == 422

    session_context.assert_not_called()


@pytest.mark.parametrize(
    "value",
    [
        "",
        "invalid",
        "2024-02-30",
        "2024-7-10",
        "10/07/2024",
        "2024-07-10T00:00:00Z",
        "1720569600",
        "0000-01-01",
        "0001-01-29",
        "9999-12-31",
    ],
)
async def test_invalid_report_date(
    client: AsyncClient,
    session_context: MagicMock,
    value: str,
) -> None:
    response = await client.get(
        ENDPOINT,
        params={"date": value},
    )

    assert response.status_code == 422

    session_context.assert_not_called()


@pytest.mark.parametrize(
    "error",
    [
        OperationalError(None, None, Exception("Database unavailable")),
        InterfaceError(None, None, Exception("Connection closed")),
        TimeoutError("Connection pool exhausted"),
    ],
)
async def test_reporting_database_unavailable(
    client: AsyncClient,
    reporting_service: MagicMock,
    error: Exception,
) -> None:
    reporting_service.generate_daily_report.side_effect = error

    response = await client.get(
        ENDPOINT,
        params={"date": "2024-07-10"},
    )

    assert response.status_code == 503
    assert response.json() == {
        "detail": "Reporting database unavailable",
    }


async def test_reporting_session_unavailable(
    client: AsyncClient,
    session_context: MagicMock,
) -> None:
    session_context.return_value.__enter__.side_effect = OperationalError(
        None,
        None,
        Exception("Connection unavailable"),
    )

    response = await client.get(
        ENDPOINT,
        params={"date": "2024-07-10"},
    )

    assert response.status_code == 503
    assert response.json() == {
        "detail": "Reporting database unavailable",
    }


async def test_unexpected_reporting_error(
    client: AsyncClient,
    reporting_service: MagicMock,
) -> None:
    reporting_service.generate_daily_report.side_effect = RuntimeError(
        "Unexpected reporting failure"
    )

    response = await client.get(
        ENDPOINT,
        params={"date": "2024-07-10"},
    )

    assert response.status_code == 500
    assert response.text == "Internal Server Error"


async def test_reporting_openapi_schema(
    client: AsyncClient,
) -> None:
    response = await client.get("/openapi.json")

    assert response.status_code == 200

    operation = response.json()["paths"][ENDPOINT]["get"]

    assert operation["tags"] == ["Reporting"]

    parameter = operation["parameters"][0]

    assert parameter["name"] == "date"
    assert parameter["in"] == "query"
    assert parameter["required"] is True

    assert "200" in operation["responses"]
    assert "422" in operation["responses"]
    assert "503" in operation["responses"]
