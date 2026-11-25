"""Centralized application configuration."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, HttpUrl, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class BaseConfiguration(BaseSettings):
    """Shared configuration behavior."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        validate_default=True,
    )


class ApplicationSettings(BaseConfiguration):
    """General application configuration."""

    app_name: str = "smart-farm-data-platform"

    app_env: Literal[
        "development",
        "testing",
        "staging",
        "production",
    ] = "development"

    log_level: Literal[
        "DEBUG",
        "INFO",
        "WARNING",
        "ERROR",
        "CRITICAL",
    ] = "INFO"

    api_port: int = Field(default=8000, ge=1, le=65535)


class DatabaseSettings(BaseConfiguration):
    """PostgreSQL connection configuration."""

    postgres_host: str = Field(default="postgres", min_length=1)
    postgres_port: int = Field(default=5432, ge=1, le=65535)
    postgres_db: str = Field(min_length=1)
    postgres_user: str = Field(min_length=1)
    postgres_password: SecretStr = Field(min_length=1)


class SimulatorSettings(BaseConfiguration):
    """Sensor data simulator configuration."""

    api_base_url: HttpUrl = HttpUrl("http://api:8000")
    data_dir: Path = Path("/data")
    ingestion_concurrency: int = Field(default=20, ge=1, le=1000)


@lru_cache(maxsize=1)
def get_application_settings() -> ApplicationSettings:
    """Return cached application settings."""
    return ApplicationSettings()


@lru_cache(maxsize=1)
def get_database_settings() -> DatabaseSettings:
    """Return cached database settings."""
    return DatabaseSettings.model_validate({})


@lru_cache(maxsize=1)
def get_simulator_settings() -> SimulatorSettings:
    """Return cached simulator settings."""
    return SimulatorSettings()
