"""Register reference entities from source Parquet datasets."""

import logging
from collections.abc import Awaitable, Callable
from contextlib import closing
from functools import partial

import httpx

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
    ReferenceRegistrationResult,
    RegistrationResult,
)
from smart_farm_simulator.serialization.serializer import (
    PayloadSerializationError,
    serialize_cow,
    serialize_sensor,
)

logger = logging.getLogger(__name__)


class RegistrationService:
    """Coordinate cow and sensor registration."""

    def __init__(
        self,
        reader: ParquetDatasetReader,
        client: SmartFarmClient,
        retry_executor: RetryExecutor,
    ) -> None:
        self._reader = reader
        self._client = client
        self._retry_executor = retry_executor

    @staticmethod
    def _record_response(
        result: RegistrationResult,
        execution: RetryResult,
    ) -> None:
        """Record the final outcome of an HTTP operation."""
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

        else:
            result.http_errors += 1

        if status_code not in {200, 201}:
            logger.warning(
                "Registration failed: dataset=%s; status=%d; category=%s; attempts=%d",
                result.dataset,
                status_code,
                category,
                execution.attempts,
            )

    async def _register_dataset[T](
        self,
        dataset: DatasetType,
        serializer: Callable[[DatasetRecord], T],
        submit: Callable[[T], Awaitable[httpx.Response]],
    ) -> RegistrationResult:
        """Register individual records from a reference dataset."""
        result = RegistrationResult(dataset=dataset)

        logger.info(
            "Starting reference registration: dataset=%s",
            dataset,
        )

        with closing(self._reader.iter_records(dataset)) as records:
            for record in records:
                result.total += 1

                try:
                    registration = serializer(record)

                except PayloadSerializationError as exc:
                    result.serialization_errors += 1

                    logger.warning(
                        "Registration serialization failed: "
                        "dataset=%s; record=%d; error=%s",
                        dataset,
                        result.total,
                        exc,
                    )

                    continue

                try:
                    execution = await self._retry_executor.execute(
                        partial(submit, registration)
                    )

                except RetryExhaustedError as exc:
                    result.transport_errors += 1
                    result.attempts += exc.attempts
                    result.retries += exc.attempts - 1

                    logger.warning(
                        "Registration transport retries exhausted: "
                        "dataset=%s; record=%d; attempts=%d",
                        dataset,
                        result.total,
                        exc.attempts,
                    )

                    continue

                self._record_response(result, execution)

        logger.info(
            "Reference registration completed: dataset=%s; "
            "total=%d; created=%d; existing=%d; "
            "failed=%d; retries=%d",
            dataset,
            result.total,
            result.created,
            result.existing,
            result.failed,
            result.retries,
        )

        return result

    async def register_cows(self) -> RegistrationResult:
        """Register all source cows."""
        return await self._register_dataset(
            dataset=DatasetType.COWS,
            serializer=serialize_cow,
            submit=self._client.register_cow,
        )

    async def register_sensors(self) -> RegistrationResult:
        """Register all source sensors."""
        return await self._register_dataset(
            dataset=DatasetType.SENSORS,
            serializer=serialize_sensor,
            submit=self._client.register_sensor,
        )

    async def register_all(self) -> ReferenceRegistrationResult:
        """Register cows and sensors before measurement ingestion."""
        cows = await self.register_cows()
        sensors = await self.register_sensors()

        return ReferenceRegistrationResult(
            cows=cows,
            sensors=sensors,
        )
