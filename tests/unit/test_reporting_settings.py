"""Tests for reporting configuration."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from smart_farm.core.config import (
    ReportingSettings,
    get_reporting_settings,
)


@pytest.fixture(autouse=True)
def clean_environment(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.chdir(tmp_path)

    for variable in (
        "WEIGHT_LOSS_THRESHOLD",
        "MILK_PRODUCTION_DROP_THRESHOLD",
        "MILK_COVERAGE_DROP_THRESHOLD",
        "WEIGHT_MIN_HISTORY_DAYS",
        "MILK_MIN_HISTORY_DAYS",
    ):
        monkeypatch.delenv(variable, raising=False)


def test_reporting_defaults() -> None:
    settings = ReportingSettings()

    assert settings.weight_loss_threshold == 5.0
    assert settings.milk_production_drop_threshold == 20.0
    assert settings.milk_coverage_drop_threshold == 30.0
    assert settings.weight_min_history_days == 7
    assert settings.milk_min_history_days == 5


def test_reporting_environment_override(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("WEIGHT_LOSS_THRESHOLD", "8")
    monkeypatch.setenv("MILK_PRODUCTION_DROP_THRESHOLD", "25")
    monkeypatch.setenv("MILK_COVERAGE_DROP_THRESHOLD", "40")
    monkeypatch.setenv("WEIGHT_MIN_HISTORY_DAYS", "10")
    monkeypatch.setenv("MILK_MIN_HISTORY_DAYS", "6")

    settings = ReportingSettings()

    assert settings.weight_loss_threshold == 8
    assert settings.milk_production_drop_threshold == 25
    assert settings.milk_coverage_drop_threshold == 40
    assert settings.weight_min_history_days == 10
    assert settings.milk_min_history_days == 6


@pytest.mark.parametrize(
    ("variable", "value"),
    [
        ("WEIGHT_LOSS_THRESHOLD", "0"),
        ("WEIGHT_LOSS_THRESHOLD", "101"),
        ("WEIGHT_LOSS_THRESHOLD", "nan"),
        ("MILK_PRODUCTION_DROP_THRESHOLD", "-1"),
        ("MILK_PRODUCTION_DROP_THRESHOLD", "inf"),
        ("MILK_COVERAGE_DROP_THRESHOLD", "101"),
        ("WEIGHT_MIN_HISTORY_DAYS", "0"),
        ("WEIGHT_MIN_HISTORY_DAYS", "31"),
        ("MILK_MIN_HISTORY_DAYS", "0"),
        ("MILK_MIN_HISTORY_DAYS", "8"),
    ],
)
def test_invalid_reporting_settings(
    monkeypatch: pytest.MonkeyPatch,
    variable: str,
    value: str,
) -> None:
    monkeypatch.setenv(variable, value)

    with pytest.raises(ValidationError):
        ReportingSettings()


def test_cached_reporting_settings() -> None:
    get_reporting_settings.cache_clear()

    try:
        assert get_reporting_settings() is get_reporting_settings()
    finally:
        get_reporting_settings.cache_clear()
