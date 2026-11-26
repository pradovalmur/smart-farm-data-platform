"""Unit tests for incremental Parquet dataset reading."""

from datetime import date
from pathlib import Path
from unittest.mock import MagicMock, patch

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from smart_farm_simulator.datasets.reader import (
    DatasetReadError,
    DatasetSchemaError,
    ParquetDatasetReader,
)
from smart_farm_simulator.datasets.schemas import DatasetType


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    """Create synthetic source datasets."""
    pq.write_table(
        pa.table(
            {
                "id": ["cow-1", "cow-2"],
                "name": ["Bella", "Daisy"],
                "birthdate": [
                    date(2020, 1, 1),
                    date(2021, 2, 1),
                ],
            }
        ),
        tmp_path / "cows.parquet",
    )

    pq.write_table(
        pa.table(
            {
                "id": ["sensor-1", "sensor-2"],
                "unit": ["kg", "L"],
            }
        ),
        tmp_path / "sensors.parquet",
    )

    pq.write_table(
        pa.table(
            {
                "sensor_id": [
                    "sensor-1",
                    "sensor-2",
                    "sensor-1",
                    "sensor-2",
                    "sensor-2",
                ],
                "cow_id": ["cow-1"] * 5,
                "timestamp": [1720605600.0 + index for index in range(5)],
                "value": [
                    450.5,
                    12.5,
                    None,
                    -1.0,
                    0.0,
                ],
                "__index_level_0__": list(range(5)),
            }
        ),
        tmp_path / "measurements.parquet",
    )

    return tmp_path


@pytest.fixture
def reader(data_dir: Path) -> ParquetDatasetReader:
    """Create a reader using small batches."""
    return ParquetDatasetReader(
        data_dir=data_dir,
        batch_size=2,
    )


@pytest.mark.unit
def test_read_cows(reader: ParquetDatasetReader) -> None:
    records = list(reader.iter_records(DatasetType.COWS))

    assert len(records) == 2

    assert records[0] == {
        "id": "cow-1",
        "name": "Bella",
        "birthdate": date(2020, 1, 1),
    }


@pytest.mark.unit
def test_read_sensors(reader: ParquetDatasetReader) -> None:
    records = list(reader.iter_records(DatasetType.SENSORS))

    assert records == [
        {"id": "sensor-1", "unit": "kg"},
        {"id": "sensor-2", "unit": "L"},
    ]


@pytest.mark.unit
def test_read_measurements(
    reader: ParquetDatasetReader,
) -> None:
    records = list(reader.iter_records(DatasetType.MEASUREMENTS))

    assert len(records) == 5

    assert records[0] == {
        "sensor_id": "sensor-1",
        "cow_id": "cow-1",
        "timestamp": 1720605600.0,
        "value": 450.5,
    }


@pytest.mark.unit
def test_incremental_batches(
    reader: ParquetDatasetReader,
) -> None:
    batches = list(reader.iter_batches(DatasetType.MEASUREMENTS))

    assert len(batches) == 3
    assert [len(batch) for batch in batches] == [2, 2, 1]


@pytest.mark.unit
@pytest.mark.parametrize(
    ("dataset", "expected"),
    [
        (DatasetType.COWS, 2),
        (DatasetType.SENSORS, 2),
        (DatasetType.MEASUREMENTS, 5),
    ],
)
def test_count_rows(
    reader: ParquetDatasetReader,
    dataset: DatasetType,
    expected: int,
) -> None:
    assert reader.count_rows(dataset) == expected


@pytest.mark.unit
def test_ignore_additional_columns(
    reader: ParquetDatasetReader,
) -> None:
    records = list(reader.iter_records(DatasetType.MEASUREMENTS))

    for record in records:
        assert set(record) == {
            "sensor_id",
            "cow_id",
            "timestamp",
            "value",
        }


@pytest.mark.unit
def test_preserve_invalid_measurement_values(
    reader: ParquetDatasetReader,
) -> None:
    records = list(reader.iter_records(DatasetType.MEASUREMENTS))

    assert [record["value"] for record in records] == [
        450.5,
        12.5,
        None,
        -1.0,
        0.0,
    ]


@pytest.mark.unit
def test_missing_required_columns(tmp_path: Path) -> None:
    pq.write_table(
        pa.table({"id": ["cow-1"]}),
        tmp_path / "cows.parquet",
    )

    reader = ParquetDatasetReader(tmp_path)

    with pytest.raises(
        DatasetSchemaError,
        match="Missing required columns",
    ):
        list(reader.iter_records(DatasetType.COWS))


@pytest.mark.unit
def test_missing_file(tmp_path: Path) -> None:
    reader = ParquetDatasetReader(tmp_path)

    with pytest.raises(
        DatasetReadError,
        match="Dataset file not found",
    ):
        reader.count_rows(DatasetType.COWS)


@pytest.mark.unit
def test_corrupted_file(tmp_path: Path) -> None:
    path = tmp_path / "cows.parquet"
    path.write_bytes(b"invalid parquet content")

    reader = ParquetDatasetReader(tmp_path)

    with pytest.raises(
        DatasetReadError,
        match="Unable to open dataset",
    ):
        reader.count_rows(DatasetType.COWS)


@pytest.mark.unit
def test_empty_dataset(tmp_path: Path) -> None:
    pq.write_table(
        pa.table(
            {
                "id": pa.array([], type=pa.string()),
                "unit": pa.array([], type=pa.string()),
            }
        ),
        tmp_path / "sensors.parquet",
    )

    reader = ParquetDatasetReader(tmp_path)

    assert reader.count_rows(DatasetType.SENSORS) == 0
    assert list(reader.iter_records(DatasetType.SENSORS)) == []


@pytest.mark.unit
@pytest.mark.parametrize("batch_size", [0, -1])
def test_invalid_batch_size(
    tmp_path: Path,
    batch_size: int,
) -> None:
    with pytest.raises(
        ValueError,
        match="Batch size must be greater than zero",
    ):
        ParquetDatasetReader(
            tmp_path,
            batch_size=batch_size,
        )


@pytest.mark.unit
def test_failure_during_batch_read(
    reader: ParquetDatasetReader,
) -> None:
    parquet = MagicMock()

    parquet.iter_batches.side_effect = OSError("Simulated read failure")

    with (
        patch.object(
            reader,
            "_open",
            return_value=parquet,
        ),
        pytest.raises(
            DatasetReadError,
            match="Unable to read dataset",
        ),
    ):
        list(reader.iter_batches(DatasetType.MEASUREMENTS))

    parquet.close.assert_called_once()


@pytest.mark.unit
def test_close_iterator_early(
    reader: ParquetDatasetReader,
) -> None:
    parquet = MagicMock()
    batch = MagicMock()

    batch.to_pylist.return_value = [{"id": "cow-1"}]
    parquet.iter_batches.return_value = iter([batch])

    with patch.object(
        reader,
        "_open",
        return_value=parquet,
    ):
        batches = reader.iter_batches(DatasetType.COWS)

        assert next(batches) == [{"id": "cow-1"}]

        batches.close()

    parquet.close.assert_called_once()
