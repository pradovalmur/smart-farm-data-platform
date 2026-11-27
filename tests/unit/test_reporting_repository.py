"""Unit tests for analytical reporting repositories."""

from datetime import UTC, date, datetime
from decimal import Decimal
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from smart_farm.reporting.results import (
    DailyMilkProduction,
    EligibleCow,
    LatestCowWeight,
    MilkHistoricalBaseline,
    RollingAverageWeight,
)
from smart_farm.repositories.reporting import ReportingRepository


@pytest.fixture
def session() -> MagicMock:
    return MagicMock(spec=Session)


def test_daily_milk_production(session: MagicMock) -> None:
    cow_id = uuid4()

    session.execute.return_value = [
        (cow_id, 19.0, 4, 4.75),
    ]

    repository = ReportingRepository(session)

    result = repository.get_daily_milk_production(date(2024, 7, 10))

    assert result == [
        DailyMilkProduction(
            cow_id=cow_id,
            daily_milk_liters=19.0,
            milk_measurement_count=4,
            average_milk_per_measurement=4.75,
        )
    ]

    session.execute.assert_called_once()
    session.commit.assert_not_called()
    session.rollback.assert_not_called()


def test_daily_milk_production_zero(
    session: MagicMock,
) -> None:
    cow_id = uuid4()

    session.execute.return_value = [
        (cow_id, 0.0, 1, 0.0),
    ]

    result = ReportingRepository(session).get_daily_milk_production(date(2024, 7, 10))

    assert result == [
        DailyMilkProduction(
            cow_id=cow_id,
            daily_milk_liters=0.0,
            milk_measurement_count=1,
            average_milk_per_measurement=0.0,
        )
    ]


def test_daily_milk_production_missing_data(
    session: MagicMock,
) -> None:
    cow_id = uuid4()

    session.execute.return_value = [
        (cow_id, None, 0, None),
    ]

    result = ReportingRepository(session).get_daily_milk_production(date(2024, 7, 10))

    assert result == [
        DailyMilkProduction(
            cow_id=cow_id,
            daily_milk_liters=None,
            milk_measurement_count=0,
            average_milk_per_measurement=None,
        )
    ]


def test_daily_milk_production_multiple_cows(
    session: MagicMock,
) -> None:
    cow_one = uuid4()
    cow_two = uuid4()
    cow_three = uuid4()

    session.execute.return_value = [
        (cow_one, 19.0, 4, 4.75),
        (cow_two, 0.0, 1, 0.0),
        (cow_three, None, 0, None),
    ]

    result = ReportingRepository(session).get_daily_milk_production(date(2024, 7, 10))

    assert len(result) == 3

    assert result[0].daily_milk_liters == 19.0
    assert result[1].daily_milk_liters == 0.0
    assert result[2].daily_milk_liters is None

    session.execute.assert_called_once()


def test_daily_milk_production_no_eligible_cows(
    session: MagicMock,
) -> None:
    session.execute.return_value = []

    result = ReportingRepository(session).get_daily_milk_production(date(2020, 1, 1))

    assert result == []


def test_daily_milk_production_query(
    session: MagicMock,
) -> None:
    report_date = date(2024, 7, 10)

    session.execute.return_value = []

    ReportingRepository(session).get_daily_milk_production(report_date)

    statement = session.execute.call_args.args[0]

    engine = create_engine("postgresql+psycopg://")

    try:
        compiled = statement.compile(dialect=engine.dialect)
    finally:
        engine.dispose()

    sql = str(compiled)
    parameters = compiled.params

    assert "sum(measurements.value)" in sql
    assert "count(measurements.id)" in sql
    assert "avg(measurements.value)" in sql
    assert "JOIN sensors" in sql
    assert "sensors.unit =" in sql
    assert "measurements.measured_at >=" in sql
    assert "measurements.measured_at <" in sql
    assert "GROUP BY measurements.cow_id" in sql
    assert "LEFT OUTER JOIN" in sql
    assert "coalesce(" in sql
    assert "cows.birthdate <=" in sql
    assert "ORDER BY cows.id" in sql

    assert "L" in parameters.values()
    assert report_date in parameters.values()
    assert 0 in parameters.values()

    assert datetime(2024, 7, 10, tzinfo=UTC) in parameters.values()

    assert datetime(2024, 7, 11, tzinfo=UTC) in parameters.values()

    session.execute.assert_called_once()


def test_latest_cow_weight(session: MagicMock) -> None:
    cow_id = uuid4()
    measured_at = datetime(2024, 7, 10, 18, tzinfo=UTC)

    session.execute.return_value = [
        (cow_id, 550.5, measured_at),
    ]

    result = ReportingRepository(session).get_latest_cow_weight(date(2024, 7, 10))

    assert result == [
        LatestCowWeight(
            cow_id=cow_id,
            latest_weight_kg=550.5,
            latest_weight_at=measured_at,
        )
    ]

    session.execute.assert_called_once()
    session.commit.assert_not_called()
    session.rollback.assert_not_called()


def test_latest_cow_weight_missing_data(
    session: MagicMock,
) -> None:
    cow_id = uuid4()

    session.execute.return_value = [
        (cow_id, None, None),
    ]

    result = ReportingRepository(session).get_latest_cow_weight(date(2024, 7, 10))

    assert result == [
        LatestCowWeight(
            cow_id=cow_id,
            latest_weight_kg=None,
            latest_weight_at=None,
        )
    ]


def test_latest_cow_weight_historical_measurement(
    session: MagicMock,
) -> None:
    cow_id = uuid4()
    measured_at = datetime(2024, 7, 5, 10, tzinfo=UTC)

    session.execute.return_value = [
        (cow_id, 549.2, measured_at),
    ]

    result = ReportingRepository(session).get_latest_cow_weight(date(2024, 7, 10))

    assert result[0].latest_weight_kg == 549.2
    assert result[0].latest_weight_at == measured_at


def test_latest_cow_weight_multiple_cows(
    session: MagicMock,
) -> None:
    cow_one = uuid4()
    cow_two = uuid4()
    cow_three = uuid4()

    measured_at = datetime(2024, 7, 10, 10, tzinfo=UTC)

    session.execute.return_value = [
        (cow_one, 550.0, measured_at),
        (cow_two, 545.0, measured_at),
        (cow_three, None, None),
    ]

    result = ReportingRepository(session).get_latest_cow_weight(date(2024, 7, 10))

    assert len(result) == 3
    assert result[0].latest_weight_kg == 550.0
    assert result[1].latest_weight_kg == 545.0
    assert result[2].latest_weight_kg is None

    session.execute.assert_called_once()


def test_latest_cow_weight_no_eligible_cows(
    session: MagicMock,
) -> None:
    session.execute.return_value = []

    result = ReportingRepository(session).get_latest_cow_weight(date(1900, 1, 1))

    assert result == []


def test_latest_cow_weight_query(
    session: MagicMock,
) -> None:
    report_date = date(2024, 7, 10)

    session.execute.return_value = []

    ReportingRepository(session).get_latest_cow_weight(report_date)

    statement = session.execute.call_args.args[0]

    engine = create_engine("postgresql+psycopg://")

    try:
        compiled = statement.compile(dialect=engine.dialect)
    finally:
        engine.dispose()

    sql = str(compiled)
    parameters = compiled.params

    assert "LEFT OUTER JOIN LATERAL" in sql
    assert "JOIN sensors" in sql
    assert "measurements.cow_id = cows.id" in sql
    assert "sensors.unit =" in sql
    assert "measurements.value >" in sql
    assert "measurements.measured_at <" in sql
    assert "measurements.measured_at DESC" in sql
    assert "measurements.id DESC" in sql
    assert "LIMIT" in sql
    assert "cows.birthdate <=" in sql
    assert "ORDER BY cows.id" in sql

    assert "kg" in parameters.values()
    assert report_date in parameters.values()
    assert 0 in parameters.values()
    assert 1 in parameters.values()

    assert datetime(2024, 7, 11, tzinfo=UTC) in parameters.values()

    session.execute.assert_called_once()


def test_rolling_average_weight(session: MagicMock) -> None:
    cow_id = uuid4()

    session.execute.return_value = [
        (cow_id, 550.2, 85, 30),
    ]

    result = ReportingRepository(session).get_rolling_average_weight(date(2024, 7, 10))

    assert result == [
        RollingAverageWeight(
            cow_id=cow_id,
            average_weight_30d_kg=550.2,
            weight_measurement_count_30d=85,
            weight_measurement_days_30d=30,
        )
    ]

    session.execute.assert_called_once()
    session.commit.assert_not_called()
    session.rollback.assert_not_called()


def test_rolling_average_weight_missing_data(
    session: MagicMock,
) -> None:
    cow_id = uuid4()

    session.execute.return_value = [
        (cow_id, None, 0, 0),
    ]

    result = ReportingRepository(session).get_rolling_average_weight(date(2024, 7, 10))

    assert result == [
        RollingAverageWeight(
            cow_id=cow_id,
            average_weight_30d_kg=None,
            weight_measurement_count_30d=0,
            weight_measurement_days_30d=0,
        )
    ]


def test_rolling_average_weight_partial_history(
    session: MagicMock,
) -> None:
    cow_id = uuid4()

    session.execute.return_value = [
        (cow_id, 548.5, 12, 5),
    ]

    result = ReportingRepository(session).get_rolling_average_weight(date(2024, 7, 10))

    assert result[0].average_weight_30d_kg == 548.5
    assert result[0].weight_measurement_count_30d == 12
    assert result[0].weight_measurement_days_30d == 5


def test_rolling_average_weight_multiple_cows(
    session: MagicMock,
) -> None:
    session.execute.return_value = [
        (uuid4(), 550.0, 90, 30),
        (uuid4(), 545.0, 10, 4),
        (uuid4(), None, 0, 0),
    ]

    result = ReportingRepository(session).get_rolling_average_weight(date(2024, 7, 10))

    assert len(result) == 3
    assert result[0].average_weight_30d_kg == 550.0
    assert result[1].weight_measurement_days_30d == 4
    assert result[2].average_weight_30d_kg is None

    session.execute.assert_called_once()


def test_rolling_average_weight_no_eligible_cows(
    session: MagicMock,
) -> None:
    session.execute.return_value = []

    result = ReportingRepository(session).get_rolling_average_weight(date(1900, 1, 1))

    assert result == []


def test_rolling_average_weight_query(
    session: MagicMock,
) -> None:
    report_date = date(2024, 7, 10)

    session.execute.return_value = []

    ReportingRepository(session).get_rolling_average_weight(report_date)

    statement = session.execute.call_args.args[0]

    engine = create_engine("postgresql+psycopg://")

    try:
        compiled = statement.compile(dialect=engine.dialect)
    finally:
        engine.dispose()

    sql = str(compiled)
    parameters = compiled.params

    assert "avg(measurements.value)" in sql
    assert "count(measurements.id)" in sql
    assert "DISTINCT" in sql
    assert "timezone(" in sql
    assert "JOIN sensors" in sql
    assert "sensors.unit =" in sql
    assert "measurements.value >" in sql
    assert "measurements.measured_at >=" in sql
    assert "measurements.measured_at <" in sql
    assert "GROUP BY measurements.cow_id" in sql
    assert "LEFT OUTER JOIN" in sql
    assert "coalesce(" in sql
    assert "cows.birthdate <=" in sql
    assert "ORDER BY cows.id" in sql

    assert "kg" in parameters.values()
    assert "UTC" in parameters.values()
    assert report_date in parameters.values()
    assert 0 in parameters.values()

    assert datetime(2024, 6, 11, tzinfo=UTC) in parameters.values()

    assert datetime(2024, 7, 11, tzinfo=UTC) in parameters.values()

    session.execute.assert_called_once()


def test_milk_historical_baseline(
    session: MagicMock,
) -> None:
    cow_id = uuid4()

    session.execute.return_value = [
        (cow_id, 4.75, Decimal("3.5"), 7),
    ]

    result = ReportingRepository(session).get_milk_historical_baseline(
        date(2024, 7, 10)
    )

    assert result == [
        MilkHistoricalBaseline(
            cow_id=cow_id,
            average_milk_per_measurement_7d=4.75,
            average_daily_measurement_count_7d=3.5,
            milk_measurement_days_7d=7,
        )
    ]

    assert isinstance(
        result[0].average_daily_measurement_count_7d,
        float,
    )

    session.execute.assert_called_once()
    session.commit.assert_not_called()


def test_milk_historical_baseline_missing(
    session: MagicMock,
) -> None:
    cow_id = uuid4()

    session.execute.return_value = [
        (cow_id, None, None, 0),
    ]

    result = ReportingRepository(session).get_milk_historical_baseline(
        date(2024, 7, 10)
    )

    assert result == [
        MilkHistoricalBaseline(cow_id, None, None, 0),
    ]


def test_milk_historical_baseline_zero(
    session: MagicMock,
) -> None:
    cow_id = uuid4()

    session.execute.return_value = [
        (cow_id, 0.0, Decimal("2.0"), 5),
    ]

    result = ReportingRepository(session).get_milk_historical_baseline(
        date(2024, 7, 10)
    )

    assert result == [
        MilkHistoricalBaseline(cow_id, 0.0, 2.0, 5),
    ]


def test_milk_historical_baseline_empty(
    session: MagicMock,
) -> None:
    session.execute.return_value = []

    result = ReportingRepository(session).get_milk_historical_baseline(date(1900, 1, 1))

    assert result == []


def test_milk_historical_baseline_query(
    session: MagicMock,
) -> None:
    report_date = date(2024, 7, 10)
    session.execute.return_value = []

    ReportingRepository(session).get_milk_historical_baseline(report_date)

    statement = session.execute.call_args.args[0]
    engine = create_engine("postgresql+psycopg://")

    try:
        compiled = statement.compile(dialect=engine.dialect)
    finally:
        engine.dispose()

    sql = str(compiled)
    parameters = compiled.params

    assert "avg(measurements.value)" in sql
    assert "count(measurements.id)" in sql
    assert "avg(daily_milk.daily_mean)" in sql
    assert "avg(daily_milk.daily_count)" in sql
    assert "GROUP BY measurements.cow_id" in sql
    assert "GROUP BY daily_milk.cow_id" in sql
    assert "LEFT OUTER JOIN" in sql
    assert "measurements.measured_at >=" in sql
    assert "measurements.measured_at <" in sql
    assert "cows.birthdate <=" in sql

    assert "L" in parameters.values()
    assert "UTC" in parameters.values()
    assert report_date in parameters.values()

    assert datetime(2024, 7, 3, tzinfo=UTC) in parameters.values()

    assert datetime(2024, 7, 10, tzinfo=UTC) in parameters.values()

    session.execute.assert_called_once()


def test_get_eligible_cows(session: MagicMock) -> None:
    cow_one = uuid4()
    cow_two = uuid4()

    session.execute.return_value = [
        (cow_one, "Anne #4"),
        (cow_two, "Joanne #6"),
    ]

    result = ReportingRepository(session).get_eligible_cows(date(2024, 7, 10))

    assert result == [
        EligibleCow(cow_one, "Anne #4"),
        EligibleCow(cow_two, "Joanne #6"),
    ]

    session.execute.assert_called_once()
    session.commit.assert_not_called()


def test_get_eligible_cows_empty(session: MagicMock) -> None:
    session.execute.return_value = []

    result = ReportingRepository(session).get_eligible_cows(date(1900, 1, 1))

    assert result == []


def test_get_eligible_cows_query(session: MagicMock) -> None:
    report_date = date(2024, 7, 10)

    session.execute.return_value = []

    ReportingRepository(session).get_eligible_cows(report_date)

    statement = session.execute.call_args.args[0]
    engine = create_engine("postgresql+psycopg://")

    try:
        compiled = statement.compile(dialect=engine.dialect)
    finally:
        engine.dispose()

    sql = str(compiled)

    assert "SELECT cows.id, cows.name" in sql
    assert "cows.birthdate <=" in sql
    assert "ORDER BY cows.id" in sql
    assert report_date in compiled.params.values()

    session.execute.assert_called_once()
