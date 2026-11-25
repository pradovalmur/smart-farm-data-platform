"""Application configuration tests."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from smart_farm.core.config import (
    ApplicationSettings,
    DatabaseSettings,
    SimulatorSettings,
)


@pytest.fixture(autouse=True)
def clean_environment(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Isolate configuration tests from local environment variables."""
    monkeypatch.chdir(tmp_path)

    variables = (
        "APP_NAME",
        "APP_ENV",
        "LOG_LEVEL",
        "API_PORT",
        "POSTGRES_HOST",
        "POSTGRES_PORT",
        "POSTGRES_DB",
        "POSTGRES_USER",
        "POSTGRES_PASSWORD",
        "API_BASE_URL",
        "DATA_DIR",
        "INGESTION_CONCURRENCY",
    )

    for variable in variables:
        monkeypatch.delenv(variable, raising=False)


@pytest.mark.unit
def test_application_defaults() -> None:
    settings = ApplicationSettings()

    assert settings.app_name == "smart-farm-data-platform"
    assert settings.app_env == "development"
    assert settings.log_level == "INFO"
    assert settings.api_port == 8000


@pytest.mark.unit
def test_environment_override(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("LOG_LEVEL", "WARNING")

    settings = ApplicationSettings()

    assert settings.app_env == "production"
    assert settings.log_level == "WARNING"


@pytest.mark.unit
@pytest.mark.parametrize(
    ("variable", "value"),
    [
        ("APP_ENV", "invalid"),
        ("LOG_LEVEL", "invalid"),
        ("API_PORT", "0"),
        ("API_PORT", "65536"),
    ],
)
def test_invalid_application_settings(
    monkeypatch: pytest.MonkeyPatch,
    variable: str,
    value: str,
) -> None:
    monkeypatch.setenv(variable, value)

    with pytest.raises(ValidationError):
        ApplicationSettings()


@pytest.mark.unit
def test_database_settings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("POSTGRES_DB", "smart_farm")
    monkeypatch.setenv("POSTGRES_USER", "test_user")
    monkeypatch.setenv("POSTGRES_PASSWORD", "test_password")

    settings = DatabaseSettings.model_validate({})

    assert settings.postgres_db == "smart_farm"
    assert settings.postgres_user == "test_user"
    assert settings.postgres_port == 5432

    assert settings.postgres_password.get_secret_value() == ("test_password")
    assert "test_password" not in repr(settings)
    assert "test_password" not in settings.model_dump_json()


@pytest.mark.unit
def test_missing_database_credentials(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.chdir(tmp_path)

    with pytest.raises(ValidationError):
        DatabaseSettings.model_validate({})


@pytest.mark.unit
def test_simulator_settings_without_database_credentials() -> None:
    settings = SimulatorSettings()

    assert settings.ingestion_concurrency == 20
    assert settings.api_base_url.host == "api"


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
def test_cached_application_settings() -> None:
    from smart_farm.core.config import get_application_settings

    get_application_settings.cache_clear()

    try:
        first = get_application_settings()
        second = get_application_settings()

        assert first is second
    finally:
        get_application_settings.cache_clear()


@pytest.mark.unit
def test_cached_database_settings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from smart_farm.core.config import get_database_settings

    monkeypatch.setenv("POSTGRES_DB", "smart_farm")
    monkeypatch.setenv("POSTGRES_USER", "test_user")
    monkeypatch.setenv("POSTGRES_PASSWORD", "test_password")

    get_database_settings.cache_clear()

    try:
        first = get_database_settings()
        second = get_database_settings()

        assert first is second
        assert first.postgres_db == "smart_farm"
    finally:
        get_database_settings.cache_clear()


@pytest.mark.unit
def test_cached_simulator_settings() -> None:
    from smart_farm.core.config import get_simulator_settings

    get_simulator_settings.cache_clear()

    try:
        first = get_simulator_settings()
        second = get_simulator_settings()

        assert first is second
    finally:
        get_simulator_settings.cache_clear()
