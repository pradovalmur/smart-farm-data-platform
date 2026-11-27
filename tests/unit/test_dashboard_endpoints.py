"""Tests for the server-rendered reporting dashboard."""

from collections.abc import AsyncIterator, Iterator
from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException
from httpx import ASGITransport, AsyncClient

from smart_farm.api.main import app
from smart_farm.schemas.reporting import DailyReportResponse

REPORT_DATE = "2024-07-10"


@pytest.fixture
def report() -> DailyReportResponse:
    return DailyReportResponse.model_validate(
        {
            "report_date": REPORT_DATE,
            "generated_at": "2026-11-27T12:00:00Z",
            "summary": {
                "eligible_cows": 1,
                "cows_with_milk_data": 1,
                "cows_with_weight_data": 1,
                "cows_with_rolling_weight_data": 1,
                "total_daily_milk_liters": 0.0,
                "total_milk_measurements": 1,
                "average_latest_weight_kg": 500.0,
                "health_alerts": 1,
                "no_health_alerts": 0,
                "insufficient_health_data": 0,
                "data_quality_warnings": 1,
            },
            "cows": [
                {
                    "cow_id": "00000000-0000-0000-0000-000000000001",
                    "cow_name": "Bella",
                    "daily_milk_liters": 0.0,
                    "milk_measurement_count": 1,
                    "average_milk_per_measurement": 0.0,
                    "latest_weight_kg": 500.0,
                    "latest_weight_at": "2024-07-10T12:00:00Z",
                    "average_weight_30d_kg": 550.0,
                    "weight_measurement_count_30d": 90,
                    "weight_measurement_days_30d": 30,
                    "health": {
                        "health_status": "alert",
                        "has_data_quality_warning": True,
                        "weight_loss": {
                            "indicator": "weight_loss",
                            "status": "alert",
                            "threshold_percentage": 5.0,
                            "current_value": 500.0,
                            "baseline_value": 550.0,
                            "reduction_percentage": 9.09,
                        },
                        "milk_production_drop": {
                            "indicator": "milk_production_drop",
                            "status": "alert",
                            "threshold_percentage": 20.0,
                            "current_value": 0.0,
                            "baseline_value": 5.0,
                            "reduction_percentage": 100.0,
                        },
                        "milk_measurement_coverage_drop": {
                            "indicator": "milk_measurement_coverage_drop",
                            "status": "alert",
                            "threshold_percentage": 30.0,
                            "current_value": 1.0,
                            "baseline_value": 4.0,
                            "reduction_percentage": 75.0,
                        },
                    },
                },
            ],
        }
    )


@pytest.fixture
def reporting_mock(
    report: DailyReportResponse,
) -> Iterator[MagicMock]:
    with patch("smart_farm.api.routers.dashboard.get_daily_report") as mock:
        mock.return_value = report
        yield mock


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as http_client:
        yield http_client


async def test_dashboard(
    client: AsyncClient,
    reporting_mock: MagicMock,
) -> None:
    response = await client.get(
        "/dashboard",
        params={"date": REPORT_DATE},
    )

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]

    assert "Smart Farm" in response.text
    assert "Herd overview" in response.text
    assert "Bella" in response.text
    assert "500.00" in response.text
    assert "550.00" in response.text
    assert "0.00 L" in response.text
    assert "9.09%" in response.text
    assert "75.00%" in response.text
    assert "Individual cow reports" in response.text
    assert 'data-health="alert"' in response.text
    assert 'data-quality="true"' in response.text
    assert "/static/dashboard.css" in response.text
    assert "/static/dashboard.js" in response.text

    reporting_mock.assert_called_once_with(REPORT_DATE)


async def test_dashboard_default_date(
    client: AsyncClient,
    reporting_mock: MagicMock,
) -> None:
    with patch("smart_farm.api.routers.dashboard.datetime") as clock:
        now = datetime(2026, 11, 27, 12, tzinfo=UTC)
        clock.now.return_value = now

        response = await client.get("/dashboard")

    expected = (now.date() - timedelta(days=1)).isoformat()

    assert response.status_code == 200
    reporting_mock.assert_called_once_with(expected)


@pytest.mark.parametrize(
    ("status_code", "message"),
    [
        (422, "Invalid reporting date"),
        (503, "Reporting database unavailable"),
    ],
)
async def test_dashboard_error(
    client: AsyncClient,
    reporting_mock: MagicMock,
    status_code: int,
    message: str,
) -> None:
    reporting_mock.side_effect = HTTPException(
        status_code=status_code,
        detail=message,
    )

    response = await client.get(
        "/dashboard",
        params={"date": REPORT_DATE},
    )

    assert response.status_code == status_code
    assert "Unable to generate report" in response.text
    assert message in response.text
    assert 'id="report-date"' in response.text


async def test_dashboard_empty_report(
    client: AsyncClient,
    reporting_mock: MagicMock,
    report: DailyReportResponse,
) -> None:
    payload = report.model_dump()

    payload["cows"] = []
    payload["summary"] = {
        "eligible_cows": 0,
        "cows_with_milk_data": 0,
        "cows_with_weight_data": 0,
        "cows_with_rolling_weight_data": 0,
        "total_daily_milk_liters": None,
        "total_milk_measurements": 0,
        "average_latest_weight_kg": None,
        "health_alerts": 0,
        "no_health_alerts": 0,
        "insufficient_health_data": 0,
        "data_quality_warnings": 0,
    }

    reporting_mock.return_value = DailyReportResponse.model_validate(payload)

    response = await client.get(
        "/dashboard",
        params={"date": "1900-01-01"},
    )

    assert response.status_code == 200
    assert "No eligible cows for this date." in response.text
    assert "No health alerts identified." in response.text
    assert "N/A" in response.text
    assert "No matching cows found." in response.text


async def test_dashboard_escapes_cow_name(
    client: AsyncClient,
    reporting_mock: MagicMock,
    report: DailyReportResponse,
) -> None:
    report.cows[0].cow_name = "<script>alert(1)</script>"

    response = await client.get(
        "/dashboard",
        params={"date": REPORT_DATE},
    )

    assert response.status_code == 200
    assert "<script>alert(1)</script>" not in response.text
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in response.text


@pytest.mark.parametrize(
    ("path", "content_type"),
    [
        ("/static/dashboard.css", "text/css"),
        ("/static/dashboard.js", "javascript"),
    ],
)
async def test_dashboard_static_assets(
    client: AsyncClient,
    path: str,
    content_type: str,
) -> None:
    response = await client.get(path)

    assert response.status_code == 200
    assert content_type in response.headers["content-type"]
    assert response.content


@pytest.mark.parametrize(
    "value",
    ["20240710", "2024-W28-3", "2024-7-10", ""],
)
async def test_dashboard_invalid_date_format(
    client: AsyncClient,
    reporting_mock: MagicMock,
    value: str,
) -> None:
    response = await client.get(
        "/dashboard",
        params={"date": value},
    )

    assert response.status_code == 422
    assert "Report date must use YYYY-MM-DD format" in response.text

    reporting_mock.assert_not_called()
