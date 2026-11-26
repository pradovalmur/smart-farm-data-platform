"""Bounded concurrent measurement ingestion."""

import asyncio
import logging
from collections.abc import Callable
from contextlib import closing
from functools import partial
from itertools import islice

from smart_farm_simulator.datasets.reader import (
    DatasetRecord,
    ParquetDatasetReader,
)
from smart_farm_simulator.datasets.schemas import DatasetType
from smart_farm_simulator.http.client import SmartFarmClient
from smart_farm_simulator.http.errors import ResponseCategory
from smart_farm_simulator.http.retry import (
    RetryExecutor,
    RetryExhaustedError,
    RetryResult,
)
from smart_farm_simulator.ingestion.results import (
    MeasurementIngestionResult,
)
from smart_farm_simulator.serialization.serializer import (
    PayloadSerializationError,
    serialize_measurement,
)

logger = logging.getLogger(__name__)


class MeasurementIngestionService:
    """Coordinate bounded concurrent measurement ingestion."""

    def __init__(
        self,
        reader: ParquetDatasetReader,
        client: SmartFarmClient,
        retry_executor: RetryExecutor,
        concurrency: int = 20,
    ) -> None:
        if concurrency < 1:
            raise ValueError("Concurrency must be greater than zero")

        self._reader = reader
        self._client = client
        self._retry_executor = retry_executor
        self._concurrency = concurrency
        self._queue_size = concurrency * 2

    @staticmethod
    def _record_response(
        result: MeasurementIngestionResult,
        execution: RetryResult,
    ) -> None:
        """Record a final measurement submission outcome."""
        result.attempts += execution.attempts
        result.retries += execution.retries

        status_code = execution.response.status_code
        category = execution.category

        if status_code == 201:
            result.created += 1

        elif status_code == 200:
            result.existing += 1

        elif category == ResponseCategory.VALIDATION_ERROR:
            result.rejected += 1

        elif category == ResponseCategory.CONFLICT:
            result.conflicts += 1

        elif category == ResponseCategory.NOT_FOUND:
            result.not_found += 1

        else:
            result.http_errors += 1

        if status_code not in {200, 201, 400, 422}:
            logger.warning(
                "Measurement submission failed: status=%d; category=%s; attempts=%d",
                status_code,
                category,
                execution.attempts,
            )

    async def _process_record(
        self,
        record: DatasetRecord,
        result: MeasurementIngestionResult,
    ) -> None:
        """Serialize and submit an individual measurement."""
        result.total += 1

        try:
            payload = serialize_measurement(record)

        except PayloadSerializationError as exc:
            result.serialization_errors += 1

            logger.warning(
                "Measurement serialization failed: %s",
                exc,
            )

            return

        try:
            execution = await self._retry_executor.execute(
                partial(
                    self._client.submit_measurement,
                    payload,
                )
            )

        except RetryExhaustedError as exc:
            result.transport_errors += 1
            result.attempts += exc.attempts
            result.retries += exc.attempts - 1

            logger.warning(
                "Measurement transport retries exhausted: attempts=%d",
                exc.attempts,
            )

            return

        self._record_response(result, execution)

    async def _produce(
        self,
        queue: asyncio.Queue[DatasetRecord | None],
        limit: int | None,
    ) -> None:
        """Read source records and feed the bounded queue."""
        with closing(self._reader.iter_records(DatasetType.MEASUREMENTS)) as records:
            for record in islice(records, limit):
                await queue.put(record)

        for _ in range(self._concurrency):
            await queue.put(None)

    async def _worker(
        self,
        queue: asyncio.Queue[DatasetRecord | None],
        result: MeasurementIngestionResult,
        progress: Callable[[int], None] | None,
    ) -> None:
        """Consume and submit measurements from the queue."""
        while True:
            record = await queue.get()

            try:
                if record is None:
                    return

                await self._process_record(record, result)

                if progress is not None:
                    progress(result.accounted_for)

            finally:
                queue.task_done()

    async def ingest(
        self,
        *,
        limit: int | None = None,
        progress: Callable[[int], None] | None = None,
    ) -> MeasurementIngestionResult:
        """Ingest measurements with bounded concurrency."""
        if limit is not None and limit < 0:
            raise ValueError("Measurement limit cannot be negative")

        result = MeasurementIngestionResult()

        queue: asyncio.Queue[DatasetRecord | None] = asyncio.Queue(
            maxsize=self._queue_size
        )

        logger.info(
            "Starting measurement ingestion: concurrency=%d; queue_size=%d; limit=%s",
            self._concurrency,
            self._queue_size,
            limit,
        )

        async with asyncio.TaskGroup() as task_group:
            for _ in range(self._concurrency):
                task_group.create_task(self._worker(queue, result, progress))

            task_group.create_task(self._produce(queue, limit))

        logger.info(
            "Measurement ingestion completed: "
            "total=%d; accepted=%d; rejected=%d; "
            "failed=%d; retries=%d",
            result.total,
            result.accepted,
            result.rejected,
            result.failed,
            result.retries,
        )

        return result
