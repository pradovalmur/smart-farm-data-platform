"""Periodic ingestion progress reporting."""

import logging
from time import perf_counter

from smart_farm_simulator.reporting.metrics import (
    percentage,
    throughput,
)

logger = logging.getLogger(__name__)


class ProgressReporter:
    """Report ingestion progress at configurable intervals."""

    def __init__(
        self,
        expected: int,
        interval: int = 10000,
    ) -> None:
        if expected < 0:
            raise ValueError("Expected count cannot be negative")

        if interval < 1:
            raise ValueError("Progress interval must be positive")

        self._expected = expected
        self._interval = interval
        self._started = perf_counter()

    def __call__(self, processed: int) -> None:
        """Report progress after a completed record."""
        if processed % self._interval != 0 and processed != self._expected:
            return

        elapsed = perf_counter() - self._started
        rate = throughput(processed, elapsed)
        completion = percentage(processed, self._expected)

        logger.info(
            "Ingestion progress: processed=%d/%d; "
            "completion=%.2f%%; elapsed=%.2fs; "
            "throughput=%.2f records/s",
            processed,
            self._expected,
            completion,
            elapsed,
            rate,
        )
