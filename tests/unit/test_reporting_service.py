"""Tests for the consolidated reporting service."""

from datetime import UTC, date, datetime
from pathlib import Path
from unittest.mock import MagicMock
from uuid import UUID

import pytest

from smart_farm.core.config import ReportingSettings
from smart_farm.reporting.indicators import IndicatorStatus
from smart_farm.reporting.results import (
    DailyMilkProduction,
    EligibleCow,
    LatestCowWeight,
    MilkHistoricalBaseline,
    RollingAverageWeight,
)
from smart_farm.repositories.reporting import ReportingRepository
from smart_farm.services.health_indicators import HealthIndicatorService
from smart_farm.services.reporting import ReportingService

REPORT_DATE = date(2024, 7, 10)
MEASURED_AT = datetime(2024, 7, 10, 10, tzinfo=UTC)

COW_ONE = UUID("00000000-0000-0000-0000-000000000001")
COW_TWO = UUID("00000000-0000-0000-0000-000000000002")


@pytest.fixture
def repository() -> MagicMock:
    mock = MagicMock(spec=ReportingRepository)

    mock.get_eligible_cows.return_value = [
        EligibleCow(COW_ONE, "Anne"),
        EligibleCow(COW_TWO, "Joanne"),
    ]

    mock.get_daily_milk_production.return_value = [
        DailyMilkProduction(COW_ONE, 20.0, 4, 5.0),
        DailyMilkProduction(COW_TWO, 10.0, 2, 5.0),
    ]

    mock.get_latest_cow_weight.return_value = [
        LatestCowWeight(COW_ONE, 550.0, MEASURED_AT),
        LatestCowWeight(COW_TWO, 500.0, MEASURED_AT),
    ]

    mock.get_rolling_average_weight.return_value = [
        RollingAverageWeight(COW_ONE, 550.0, 90, 30),
        RollingAverageWeight(COW_TWO, 550.0, 90, 30),
    ]

    mock.get_milk_historical_baseline.return_value = [
        MilkHistoricalBaseline(COW_ONE, 5.0, 4.0, 7),
        MilkHistoricalBaseline(COW_TWO, 5.0, 4.0, 7),
    ]

    return mock


@pytest.fixture
def service(
    repository: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> ReportingService:
    monkeypatch.chdir(tmp_path)

    for variable in (
        "WEIGHT_LOSS_THRESHOLD",
        "MILK_PRODUCTION_DROP_THRESHOLD",
        "MILK_COVERAGE_DROP_THRESHOLD",
        "WEIGHT_MIN_HISTORY_DAYS",
        "MILK_MIN_HISTORY_DAYS",
    ):
        monkeypatch.delenv(variable, raising=False)

    health_service = HealthIndicatorService(ReportingSettings())

    return ReportingService(repository, health_service)


def test_generate_daily_report(
    service: ReportingService,
    repository: MagicMock,
) -> None:
    report = service.generate_daily_report(REPORT_DATE)

    assert report.report_date == REPORT_DATE
    assert report.generated_at.tzinfo is UTC
    assert len(report.cows) == 2

    first, second = report.cows

    assert first.cow_id == COW_ONE
    assert first.cow_name == "Anne"
    assert first.daily_milk_liters == 20.0
    assert first.milk_measurement_count == 4
    assert first.average_milk_per_measurement == 5.0
    assert first.latest_weight_kg == 550.0
    assert first.latest_weight_at == MEASURED_AT
    assert first.average_weight_30d_kg == 550.0
    assert first.weight_measurement_count_30d == 90
    assert first.weight_measurement_days_30d == 30
    assert first.health.health_status == IndicatorStatus.NO_ALERT

    assert second.cow_id == COW_TWO
    assert second.health.health_status == IndicatorStatus.ALERT
    assert second.health.has_data_quality_warning

    summary = report.summary

    assert summary.eligible_cows == 2
    assert summary.cows_with_milk_data == 2
    assert summary.cows_with_weight_data == 2
    assert summary.cows_with_rolling_weight_data == 2
    assert summary.total_daily_milk_liters == 30.0
    assert summary.total_milk_measurements == 6
    assert summary.average_latest_weight_kg == 525.0
    assert summary.health_alerts == 1
    assert summary.no_health_alerts == 1
    assert summary.insufficient_health_data == 0
    assert summary.data_quality_warnings == 1

    repository.get_eligible_cows.assert_called_once_with(REPORT_DATE)
    repository.get_daily_milk_production.assert_called_once_with(REPORT_DATE)
    repository.get_latest_cow_weight.assert_called_once_with(REPORT_DATE)
    repository.get_rolling_average_weight.assert_called_once_with(REPORT_DATE)
    repository.get_milk_historical_baseline.assert_called_once_with(REPORT_DATE)

    assert len(repository.method_calls) == 5


def test_empty_daily_report(
    service: ReportingService,
    repository: MagicMock,
) -> None:
    repository.get_eligible_cows.return_value = []
    repository.get_daily_milk_production.return_value = []
    repository.get_latest_cow_weight.return_value = []
    repository.get_rolling_average_weight.return_value = []
    repository.get_milk_historical_baseline.return_value = []

    report = service.generate_daily_report(REPORT_DATE)
    summary = report.summary

    assert report.cows == ()
    assert summary.eligible_cows == 0
    assert summary.cows_with_milk_data == 0
    assert summary.cows_with_weight_data == 0
    assert summary.cows_with_rolling_weight_data == 0
    assert summary.total_daily_milk_liters is None
    assert summary.total_milk_measurements == 0
    assert summary.average_latest_weight_kg is None
    assert summary.health_alerts == 0
    assert summary.no_health_alerts == 0
    assert summary.insufficient_health_data == 0
    assert summary.data_quality_warnings == 0


def test_report_with_missing_data(
    service: ReportingService,
    repository: MagicMock,
) -> None:
    repository.get_daily_milk_production.return_value = [
        DailyMilkProduction(COW_ONE, None, 0, None),
        DailyMilkProduction(COW_TWO, 10.0, 2, 5.0),
    ]

    repository.get_latest_cow_weight.return_value = [
        LatestCowWeight(COW_ONE, None, None),
        LatestCowWeight(COW_TWO, 500.0, MEASURED_AT),
    ]

    repository.get_rolling_average_weight.return_value = [
        RollingAverageWeight(COW_ONE, None, 0, 0),
        RollingAverageWeight(COW_TWO, 550.0, 90, 30),
    ]

    report = service.generate_daily_report(REPORT_DATE)

    assert len(report.cows) == 2
    assert report.cows[0].daily_milk_liters is None
    assert report.cows[0].latest_weight_kg is None

    assert report.summary.cows_with_milk_data == 1
    assert report.summary.cows_with_weight_data == 1
    assert report.summary.cows_with_rolling_weight_data == 1
    assert report.summary.total_daily_milk_liters == 10.0
    assert report.summary.average_latest_weight_kg == 500.0
    assert report.summary.insufficient_health_data == 1


def test_report_preserves_recorded_zero(
    service: ReportingService,
    repository: MagicMock,
) -> None:
    repository.get_daily_milk_production.return_value = [
        DailyMilkProduction(COW_ONE, 0.0, 1, 0.0),
        DailyMilkProduction(COW_TWO, None, 0, None),
    ]

    report = service.generate_daily_report(REPORT_DATE)

    assert report.summary.cows_with_milk_data == 1
    assert report.summary.total_daily_milk_liters == 0.0
    assert report.summary.total_milk_measurements == 1


def test_report_correlates_by_cow_id(
    service: ReportingService,
    repository: MagicMock,
) -> None:
    repository.get_daily_milk_production.return_value.reverse()
    repository.get_latest_cow_weight.return_value.reverse()
    repository.get_rolling_average_weight.return_value.reverse()
    repository.get_milk_historical_baseline.return_value.reverse()

    report = service.generate_daily_report(REPORT_DATE)

    assert report.cows[0].cow_id == COW_ONE
    assert report.cows[0].daily_milk_liters == 20.0
    assert report.cows[0].latest_weight_kg == 550.0

    assert report.cows[1].cow_id == COW_TWO
    assert report.cows[1].daily_milk_liters == 10.0
    assert report.cows[1].latest_weight_kg == 500.0


def test_report_handles_duplicate_names(
    service: ReportingService,
    repository: MagicMock,
) -> None:
    repository.get_eligible_cows.return_value = [
        EligibleCow(COW_ONE, "Anne"),
        EligibleCow(COW_TWO, "Anne"),
    ]

    report = service.generate_daily_report(REPORT_DATE)

    assert len(report.cows) == 2
    assert report.cows[0].cow_name == report.cows[1].cow_name
    assert report.cows[0].cow_id != report.cows[1].cow_id


@pytest.mark.parametrize(
    "method",
    [
        "get_daily_milk_production",
        "get_latest_cow_weight",
        "get_rolling_average_weight",
        "get_milk_historical_baseline",
    ],
)
def test_inconsistent_reporting_population(
    service: ReportingService,
    repository: MagicMock,
    method: str,
) -> None:
    getattr(repository, method).return_value = []

    with pytest.raises(
        RuntimeError,
        match="Inconsistent cow population",
    ):
        service.generate_daily_report(REPORT_DATE)
