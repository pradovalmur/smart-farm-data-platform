"""Standalone simulator configuration."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field, HttpUrl
from pydantic_settings import BaseSettings, SettingsConfigDict


class SimulatorSettings(BaseSettings):
    """Sensor data simulator configuration."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        validate_default=True,
    )

    api_base_url: HttpUrl = HttpUrl("http://localhost:8000")

    data_dir: Path = Path("../cow_data")

    batch_size: int = Field(
        default=1000,
        ge=1,
        le=100000,
    )

    http_timeout: float = Field(
        default=30.0,
        gt=0,
        allow_inf_nan=False,
    )

    http_connect_timeout: float = Field(
        default=5.0,
        gt=0,
        allow_inf_nan=False,
    )

    retry_max_attempts: int = Field(
        default=4,
        ge=1,
        le=10,
    )

    retry_base_delay: float = Field(
        default=1.0,
        gt=0,
        le=300,
        allow_inf_nan=False,
    )

    retry_max_delay: float = Field(
        default=30.0,
        gt=0,
        le=300,
        allow_inf_nan=False,
    )

    ingestion_concurrency: int = Field(
        default=20,
        ge=1,
        le=1000,
    )


@lru_cache(maxsize=1)
def get_simulator_settings() -> SimulatorSettings:
    """Return cached simulator settings."""
    return SimulatorSettings()
