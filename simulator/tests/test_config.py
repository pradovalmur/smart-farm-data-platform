"""Standalone simulator configuration tests."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from smart_farm_simulator.config import SimulatorSettings


@pytest.fixture(autouse=True)
def clean_environment(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.chdir(tmp_path)

    for variable in (
        "API_BASE_URL",
        "DATA_DIR",
        "INGESTION_CONCURRENCY",
        "BATCH_SIZE",
        "HTTP_TIMEOUT",
        "HTTP_CONNECT_TIMEOUT",
        "RETRY_MAX_ATTEMPTS",
        "RETRY_BASE_DELAY",
        "RETRY_MAX_DELAY",
        "POSTGRES_DB",
        "POSTGRES_USER",
        "POSTGRES_PASSWORD",
    ):
        monkeypatch.delenv(variable, raising=False)


@pytest.mark.unit
def test_simulator_settings_without_database_credentials() -> None:
    settings = SimulatorSettings()

    assert settings.ingestion_concurrency == 20
    assert settings.api_base_url.host == "localhost"
    assert settings.data_dir == Path("../cow_data")


@pytest.mark.unit
@pytest.mark.parametrize("value", ["0", "-1", "1001"])
def test_invalid_ingestion_concurrency(
    monkeypatch: pytest.MonkeyPatch,
    value: str,
) -> None:
    monkeypatch.setenv("INGESTION_CONCURRENCY", value)

    with pytest.raises(ValidationError):
        SimulatorSettings()


@pytest.mark.unit
def test_invalid_api_url(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("API_BASE_URL", "invalid-url")

    with pytest.raises(ValidationError):
        SimulatorSettings()


@pytest.mark.unit
def test_cached_simulator_settings() -> None:
    from smart_farm_simulator.config import get_simulator_settings

    get_simulator_settings.cache_clear()

    try:
        first = get_simulator_settings()
        second = get_simulator_settings()

        assert first is second
    finally:
        get_simulator_settings.cache_clear()


@pytest.mark.unit
def test_default_batch_size() -> None:
    settings = SimulatorSettings()

    assert settings.batch_size == 1000


@pytest.mark.unit
def test_batch_size_override(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("BATCH_SIZE", "5000")

    settings = SimulatorSettings()

    assert settings.batch_size == 5000


@pytest.mark.unit
@pytest.mark.parametrize(
    "value",
    ["0", "-1", "100001", "invalid"],
)
def test_invalid_batch_size_configuration(
    monkeypatch: pytest.MonkeyPatch,
    value: str,
) -> None:
    monkeypatch.setenv("BATCH_SIZE", value)

    with pytest.raises(ValidationError):
        SimulatorSettings()


@pytest.mark.unit
def test_default_http_timeouts() -> None:
    settings = SimulatorSettings()

    assert settings.http_timeout == 30.0
    assert settings.http_connect_timeout == 5.0


@pytest.mark.unit
def test_http_timeout_override(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("HTTP_TIMEOUT", "60")
    monkeypatch.setenv("HTTP_CONNECT_TIMEOUT", "10")

    settings = SimulatorSettings()

    assert settings.http_timeout == 60.0
    assert settings.http_connect_timeout == 10.0


@pytest.mark.unit
@pytest.mark.parametrize(
    "variable",
    ["HTTP_TIMEOUT", "HTTP_CONNECT_TIMEOUT"],
)
@pytest.mark.parametrize(
    "value",
    ["0", "-1", "nan", "inf", "-inf", "invalid"],
)
def test_invalid_http_timeout(
    monkeypatch: pytest.MonkeyPatch,
    variable: str,
    value: str,
) -> None:
    monkeypatch.setenv(variable, value)

    with pytest.raises(ValidationError):
        SimulatorSettings()


@pytest.mark.unit
def test_default_retry_settings() -> None:
    settings = SimulatorSettings()

    assert settings.retry_max_attempts == 4
    assert settings.retry_base_delay == 1.0
    assert settings.retry_max_delay == 30.0


@pytest.mark.unit
def test_retry_settings_override(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("RETRY_MAX_ATTEMPTS", "6")
    monkeypatch.setenv("RETRY_BASE_DELAY", "2")
    monkeypatch.setenv("RETRY_MAX_DELAY", "60")

    settings = SimulatorSettings()

    assert settings.retry_max_attempts == 6
    assert settings.retry_base_delay == 2.0
    assert settings.retry_max_delay == 60.0


@pytest.mark.unit
@pytest.mark.parametrize(
    "value",
    ["0", "-1", "11", "invalid"],
)
def test_invalid_retry_max_attempts(
    monkeypatch: pytest.MonkeyPatch,
    value: str,
) -> None:
    monkeypatch.setenv("RETRY_MAX_ATTEMPTS", value)

    with pytest.raises(ValidationError):
        SimulatorSettings()


@pytest.mark.unit
@pytest.mark.parametrize(
    "variable",
    ["RETRY_BASE_DELAY", "RETRY_MAX_DELAY"],
)
@pytest.mark.parametrize(
    "value",
    ["0", "-1", "301", "nan", "inf", "-inf", "invalid"],
)
def test_invalid_retry_delay(
    monkeypatch: pytest.MonkeyPatch,
    variable: str,
    value: str,
) -> None:
    monkeypatch.setenv(variable, value)

    with pytest.raises(ValidationError):
        SimulatorSettings()
