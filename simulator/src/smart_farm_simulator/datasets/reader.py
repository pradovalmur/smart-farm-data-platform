"""Incremental Parquet dataset reader."""

from collections.abc import Generator
from pathlib import Path
from typing import cast

import pyarrow.parquet as pq

from smart_farm_simulator.datasets.schemas import (
    DATASET_SCHEMAS,
    DatasetType,
)

type DatasetRecord = dict[str, object]
type DatasetBatch = list[DatasetRecord]


class DatasetReadError(Exception):
    """Raised when a source dataset cannot be read."""


class DatasetSchemaError(DatasetReadError):
    """Raised when required dataset columns are missing."""


class ParquetDatasetReader:
    """Read source datasets incrementally."""

    def __init__(
        self,
        data_dir: Path,
        batch_size: int = 1000,
    ) -> None:
        if batch_size < 1:
            raise ValueError("Batch size must be greater than zero")

        self.data_dir = data_dir
        self.batch_size = batch_size

    def _open(
        self,
        dataset: DatasetType,
    ) -> pq.ParquetFile:
        """Open a dataset and validate its required columns."""
        schema = DATASET_SCHEMAS[dataset]
        path = self.data_dir / schema.filename

        if not path.is_file():
            raise DatasetReadError(f"Dataset file not found: {path}")

        try:
            parquet = pq.ParquetFile(path)
        except Exception as exc:
            raise DatasetReadError(f"Unable to open dataset: {path}") from exc

        available_columns = set(parquet.schema_arrow.names)
        missing_columns = set(schema.columns) - available_columns

        if missing_columns:
            parquet.close()

            raise DatasetSchemaError(
                f"Missing required columns in {path.name}: "
                f"{', '.join(sorted(missing_columns))}"
            )

        return parquet

    def count_rows(self, dataset: DatasetType) -> int:
        """Return the number of records using Parquet metadata."""
        parquet = self._open(dataset)

        try:
            return int(parquet.metadata.num_rows)
        finally:
            parquet.close()

    def iter_batches(
        self,
        dataset: DatasetType,
    ) -> Generator[DatasetBatch, None, None]:
        """Yield batches containing only required columns."""
        parquet = self._open(dataset)
        schema = DATASET_SCHEMAS[dataset]

        try:
            for batch in parquet.iter_batches(
                batch_size=self.batch_size,
                columns=list(schema.columns),
            ):
                yield cast(DatasetBatch, batch.to_pylist())

        except Exception as exc:
            raise DatasetReadError(
                f"Unable to read dataset: {schema.filename}"
            ) from exc

        finally:
            parquet.close()

    def iter_records(
        self,
        dataset: DatasetType,
    ) -> Generator[DatasetRecord, None, None]:
        """Yield individual records without loading the full dataset."""
        for batch in self.iter_batches(dataset):
            yield from batch
