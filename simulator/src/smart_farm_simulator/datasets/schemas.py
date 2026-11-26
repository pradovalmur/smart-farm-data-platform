"""Dataset definitions and required columns."""

from dataclasses import dataclass
from enum import StrEnum


class DatasetType(StrEnum):
    """Supported source datasets."""

    COWS = "cows"
    SENSORS = "sensors"
    MEASUREMENTS = "measurements"


@dataclass(frozen=True, slots=True)
class DatasetSchema:
    """Source dataset definition."""

    filename: str
    columns: tuple[str, ...]


DATASET_SCHEMAS: dict[DatasetType, DatasetSchema] = {
    DatasetType.COWS: DatasetSchema(
        filename="cows.parquet",
        columns=("id", "name", "birthdate"),
    ),
    DatasetType.SENSORS: DatasetSchema(
        filename="sensors.parquet",
        columns=("id", "unit"),
    ),
    DatasetType.MEASUREMENTS: DatasetSchema(
        filename="measurements.parquet",
        columns=("sensor_id", "cow_id", "timestamp", "value"),
    ),
}
