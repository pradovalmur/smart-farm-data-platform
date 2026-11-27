"""Centralized application configuration."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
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

    db_pool_size: int = Field(default=5, ge=1, le=100)
    db_max_overflow: int = Field(default=10, ge=0, le=100)
    db_pool_timeout: int = Field(default=30, ge=1)
    db_pool_recycle: int = Field(default=1800, ge=1)
    db_connect_timeout: int = Field(default=5, ge=1)


@lru_cache(maxsize=1)
def get_application_settings() -> ApplicationSettings:
    """Return cached application settings."""
    return ApplicationSettings()


@lru_cache(maxsize=1)
def get_database_settings() -> DatabaseSettings:
    """Return cached database settings."""
    return DatabaseSettings.model_validate({})


class ReportingSettings(BaseConfiguration):
    """Reporting and health indicator configuration."""

    weight_loss_threshold: float = Field(default=5.0, gt=0, le=100, allow_inf_nan=False)
    milk_production_drop_threshold: float = Field(
        default=20.0, gt=0, le=100, allow_inf_nan=False
    )
    milk_coverage_drop_threshold: float = Field(
        default=30.0, gt=0, le=100, allow_inf_nan=False
    )

    weight_min_history_days: int = Field(default=7, ge=1, le=30)
    milk_min_history_days: int = Field(default=5, ge=1, le=7)


@lru_cache(maxsize=1)
def get_reporting_settings() -> ReportingSettings:
    """Return cached reporting settings."""
    return ReportingSettings()
