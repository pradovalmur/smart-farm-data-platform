"""Shared unit test fixtures."""

import pytest

from smart_farm.schemas.reporting import DailyReportResponse


@pytest.fixture
def report() -> DailyReportResponse:
    return DailyReportResponse.model_validate(
        {
            "report_date": "2024-07-10",
            "generated_at": "2026-11-27T12:00:00Z",
            "summary": {
                "eligible_cows": 1,
                "cows_with_milk_data": 1,
                "cows_with_weight_data": 0,
                "cows_with_rolling_weight_data": 0,
                "total_daily_milk_liters": 0.0,
                "total_milk_measurements": 1,
                "average_latest_weight_kg": None,
                "health_alerts": 0,
                "no_health_alerts": 0,
                "insufficient_health_data": 1,
                "data_quality_warnings": 1,
            },
            "cows": [
                {
                    "cow_id": "00000000-0000-0000-0000-000000000001",
                    "cow_name": "Bella",
                    "daily_milk_liters": 0.0,
                    "milk_measurement_count": 1,
                    "average_milk_per_measurement": 0.0,
                    "latest_weight_kg": None,
                    "latest_weight_at": None,
                    "average_weight_30d_kg": None,
                    "weight_measurement_count_30d": 0,
                    "weight_measurement_days_30d": 0,
                    "health": {
                        "health_status": "insufficient_data",
                        "has_data_quality_warning": True,
                        "weight_loss": {
                            "indicator": "weight_loss",
                            "status": "insufficient_data",
                            "threshold_percentage": 5.0,
                            "current_value": None,
                            "baseline_value": None,
                            "reduction_percentage": None,
                        },
                        "milk_production_drop": {
                            "indicator": "milk_production_drop",
                            "status": "insufficient_data",
                            "threshold_percentage": 20.0,
                            "current_value": 0.0,
                            "baseline_value": None,
                            "reduction_percentage": None,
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
