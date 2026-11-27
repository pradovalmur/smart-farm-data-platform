"""Unit tests for health and data quality indicators."""

from datetime import UTC, date, datetime
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from smart_farm.core.config import ReportingSettings
from smart_farm.reporting.indicators import (
    CowHealthAssessment,
    IndicatorResult,
    IndicatorStatus,
    IndicatorType,
)
from smart_farm.reporting.results import (
    DailyMilkProduction,
    LatestCowWeight,
    MilkHistoricalBaseline,
    RollingAverageWeight,
)
from smart_farm.services.health_indicators import HealthIndicatorService

REPORT_DATE = date(2024, 7, 10)
COW_ID = UUID("00000000-0000-0000-0000-000000000001")
MEASURED_AT = datetime(2024, 7, 10, 10, tzinfo=UTC)


@pytest.fixture
def service(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> HealthIndicatorService:
    monkeypatch.chdir(tmp_path)

    for variable in (
        "WEIGHT_LOSS_THRESHOLD",
        "MILK_PRODUCTION_DROP_THRESHOLD",
        "MILK_COVERAGE_DROP_THRESHOLD",
        "WEIGHT_MIN_HISTORY_DAYS",
        "MILK_MIN_HISTORY_DAYS",
    ):
        monkeypatch.delenv(variable, raising=False)

    settings = ReportingSettings()
    return HealthIndicatorService(settings)


@pytest.mark.parametrize(
    ("weight", "average", "days", "measured_at", "expected"),
    [
        (550.0, 550.0, 30, MEASURED_AT, IndicatorStatus.NO_ALERT),
        (500.0, 550.0, 30, MEASURED_AT, IndicatorStatus.ALERT),
        (522.5, 550.0, 30, MEASURED_AT, IndicatorStatus.ALERT),
        (523.0, 550.0, 30, MEASURED_AT, IndicatorStatus.NO_ALERT),
        (560.0, 550.0, 30, MEASURED_AT, IndicatorStatus.NO_ALERT),
        (500.0, 550.0, 7, MEASURED_AT, IndicatorStatus.ALERT),
        (500.0, 550.0, 6, MEASURED_AT, IndicatorStatus.INSUFFICIENT_DATA),
        (None, 550.0, 30, None, IndicatorStatus.INSUFFICIENT_DATA),
        (None, 550.0, 30, MEASURED_AT, IndicatorStatus.INSUFFICIENT_DATA),
        (500.0, None, 30, MEASURED_AT, IndicatorStatus.INSUFFICIENT_DATA),
        (500.0, 0.0, 30, MEASURED_AT, IndicatorStatus.INSUFFICIENT_DATA),
        (
            500.0,
            550.0,
            30,
            datetime(2024, 6, 10, 23, 59, tzinfo=UTC),
            IndicatorStatus.INSUFFICIENT_DATA,
        ),
        (
            500.0,
            550.0,
            30,
            datetime(2024, 6, 11, tzinfo=UTC),
            IndicatorStatus.ALERT,
        ),
        (
            500.0,
            550.0,
            30,
            datetime(2024, 7, 11, tzinfo=UTC),
            IndicatorStatus.INSUFFICIENT_DATA,
        ),
    ],
)
def test_weight_loss(
    service: HealthIndicatorService,
    weight: float | None,
    average: float | None,
    days: int,
    measured_at: datetime | None,
    expected: IndicatorStatus,
) -> None:
    result = service.evaluate_weight_loss(
        REPORT_DATE,
        LatestCowWeight(COW_ID, weight, measured_at),
        RollingAverageWeight(COW_ID, average, days * 3, days),
    )

    assert result.indicator == IndicatorType.WEIGHT_LOSS
    assert result.status == expected
    assert result.threshold_percentage == 5.0

    if expected == IndicatorStatus.INSUFFICIENT_DATA:
        assert result.reduction_percentage is None


@pytest.mark.parametrize(
    ("current", "count", "baseline", "days", "expected"),
    [
        (5.0, 4, 5.0, 7, IndicatorStatus.NO_ALERT),
        (4.0, 4, 5.0, 7, IndicatorStatus.ALERT),
        (4.01, 4, 5.0, 7, IndicatorStatus.NO_ALERT),
        (3.0, 4, 5.0, 7, IndicatorStatus.ALERT),
        (0.0, 1, 5.0, 7, IndicatorStatus.ALERT),
        (5.5, 4, 5.0, 7, IndicatorStatus.NO_ALERT),
        (3.0, 4, 5.0, 5, IndicatorStatus.ALERT),
        (3.0, 4, 5.0, 4, IndicatorStatus.INSUFFICIENT_DATA),
        (None, 0, 5.0, 7, IndicatorStatus.INSUFFICIENT_DATA),
        (3.0, 4, None, 7, IndicatorStatus.INSUFFICIENT_DATA),
        (0.0, 1, 0.0, 7, IndicatorStatus.INSUFFICIENT_DATA),
    ],
)
def test_milk_production(
    service: HealthIndicatorService,
    current: float | None,
    count: int,
    baseline: float | None,
    days: int,
    expected: IndicatorStatus,
) -> None:
    daily = DailyMilkProduction(
        COW_ID,
        current * count if current is not None else None,
        count,
        current,
    )

    historical = MilkHistoricalBaseline(COW_ID, baseline, 4.0, days)

    result = service.evaluate_milk_production(daily, historical)

    assert result.indicator == IndicatorType.MILK_PRODUCTION_DROP
    assert result.status == expected
    assert result.threshold_percentage == 20.0


@pytest.mark.parametrize(
    ("count", "baseline", "days", "expected"),
    [
        (4, 4.0, 7, IndicatorStatus.NO_ALERT),
        (2, 4.0, 7, IndicatorStatus.ALERT),
        (3, 4.0, 7, IndicatorStatus.NO_ALERT),
        (0, 4.0, 7, IndicatorStatus.ALERT),
        (2, 4.0, 4, IndicatorStatus.INSUFFICIENT_DATA),
        (0, None, 7, IndicatorStatus.INSUFFICIENT_DATA),
        (0, 0.0, 7, IndicatorStatus.INSUFFICIENT_DATA),
        (2, 4.0, 5, IndicatorStatus.ALERT),
        (3, 5.0, 7, IndicatorStatus.ALERT),
        (5, 4.0, 7, IndicatorStatus.NO_ALERT),
    ],
)
def test_milk_coverage(
    service: HealthIndicatorService,
    count: int,
    baseline: float | None,
    days: int,
    expected: IndicatorStatus,
) -> None:
    result = service.evaluate_milk_coverage(
        DailyMilkProduction(COW_ID, None, count, None),
        MilkHistoricalBaseline(COW_ID, 5.0, baseline, days),
    )

    assert result.status == expected
    assert result.threshold_percentage == 30.0
    assert result.indicator == IndicatorType.MILK_MEASUREMENT_COVERAGE_DROP


@pytest.mark.parametrize(
    ("weight", "milk", "expected"),
    [
        (
            IndicatorStatus.NO_ALERT,
            IndicatorStatus.NO_ALERT,
            IndicatorStatus.NO_ALERT,
        ),
        (
            IndicatorStatus.ALERT,
            IndicatorStatus.NO_ALERT,
            IndicatorStatus.ALERT,
        ),
        (
            IndicatorStatus.NO_ALERT,
            IndicatorStatus.ALERT,
            IndicatorStatus.ALERT,
        ),
        (
            IndicatorStatus.INSUFFICIENT_DATA,
            IndicatorStatus.NO_ALERT,
            IndicatorStatus.INSUFFICIENT_DATA,
        ),
        (
            IndicatorStatus.NO_ALERT,
            IndicatorStatus.INSUFFICIENT_DATA,
            IndicatorStatus.INSUFFICIENT_DATA,
        ),
        (
            IndicatorStatus.INSUFFICIENT_DATA,
            IndicatorStatus.ALERT,
            IndicatorStatus.ALERT,
        ),
    ],
)
def test_combined_health_status(
    weight: IndicatorStatus,
    milk: IndicatorStatus,
    expected: IndicatorStatus,
) -> None:
    assessment = CowHealthAssessment(
        weight_loss=IndicatorResult(
            IndicatorType.WEIGHT_LOSS,
            weight,
            5.0,
            None,
            None,
            None,
        ),
        milk_production_drop=IndicatorResult(
            IndicatorType.MILK_PRODUCTION_DROP,
            milk,
            20.0,
            None,
            None,
            None,
        ),
        milk_measurement_coverage_drop=IndicatorResult(
            IndicatorType.MILK_MEASUREMENT_COVERAGE_DROP,
            IndicatorStatus.ALERT,
            30.0,
            2.0,
            4.0,
            50.0,
        ),
    )

    assert assessment.health_status == expected
    assert assessment.has_data_quality_warning


def test_complete_assessment(
    service: HealthIndicatorService,
) -> None:
    result = service.assess(
        REPORT_DATE,
        DailyMilkProduction(COW_ID, 20.0, 4, 5.0),
        LatestCowWeight(COW_ID, 550.0, MEASURED_AT),
        RollingAverageWeight(COW_ID, 550.0, 90, 30),
        MilkHistoricalBaseline(COW_ID, 5.0, 4.0, 7),
    )

    assert result.health_status == IndicatorStatus.NO_ALERT
    assert not result.has_data_quality_warning
    assert result.weight_loss.reduction_percentage == 0.0
    assert result.milk_production_drop.reduction_percentage == 0.0


def test_data_quality_is_not_health_alert(
    service: HealthIndicatorService,
) -> None:
    result = service.assess(
        REPORT_DATE,
        DailyMilkProduction(COW_ID, 10.0, 2, 5.0),
        LatestCowWeight(COW_ID, 550.0, MEASURED_AT),
        RollingAverageWeight(COW_ID, 550.0, 90, 30),
        MilkHistoricalBaseline(COW_ID, 5.0, 4.0, 7),
    )

    assert result.health_status == IndicatorStatus.NO_ALERT
    assert result.has_data_quality_warning
    assert result.milk_measurement_coverage_drop.reduction_percentage == 50.0


def test_configurable_threshold(
    service: HealthIndicatorService,
) -> None:
    settings = service.settings.model_copy(update={"weight_loss_threshold": 15.0})

    result = HealthIndicatorService(settings).evaluate_weight_loss(
        REPORT_DATE,
        LatestCowWeight(COW_ID, 500.0, MEASURED_AT),
        RollingAverageWeight(COW_ID, 550.0, 90, 30),
    )

    assert result.status == IndicatorStatus.NO_ALERT
    assert result.threshold_percentage == 15.0
    assert result.reduction_percentage == pytest.approx(9.090909)


@pytest.mark.parametrize("different_input", ["latest", "rolling", "historical"])
def test_mismatched_cows(
    service: HealthIndicatorService,
    different_input: str,
) -> None:
    different_id = uuid4()

    with pytest.raises(ValueError, match="same cow"):
        service.assess(
            REPORT_DATE,
            DailyMilkProduction(COW_ID, 20.0, 4, 5.0),
            LatestCowWeight(
                different_id if different_input == "latest" else COW_ID,
                550.0,
                MEASURED_AT,
            ),
            RollingAverageWeight(
                different_id if different_input == "rolling" else COW_ID,
                550.0,
                90,
                30,
            ),
            MilkHistoricalBaseline(
                different_id if different_input == "historical" else COW_ID,
                5.0,
                4.0,
                7,
            ),
        )


def test_milk_coverage_exact_threshold_with_fractional_baseline(
    service: HealthIndicatorService,
) -> None:
    """Preserve inclusive thresholds despite floating-point precision."""
    result = service.evaluate_milk_coverage(
        DailyMilkProduction(COW_ID, 10.0, 2, 5.0),
        MilkHistoricalBaseline(
            COW_ID,
            5.0,
            20 / 7,
            7,
        ),
    )

    assert result.status == IndicatorStatus.ALERT
    assert result.reduction_percentage == pytest.approx(30.0)
    assert result.threshold_percentage == 30.0
