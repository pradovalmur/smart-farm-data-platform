"""Asynchronous retry execution with exponential backoff."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from random import SystemRandom

import httpx

from smart_farm_simulator.config import SimulatorSettings
from smart_farm_simulator.http.errors import (
    ResponseCategory,
    classify_response,
    is_retryable_exception,
)

logger = logging.getLogger(__name__)

type HttpOperation = Callable[[], Awaitable[httpx.Response]]
type SleepFunction = Callable[[float], Awaitable[None]]


@dataclass(frozen=True, slots=True)
class RetryPolicy:
    """Retry execution configuration."""

    max_attempts: int
    base_delay: float
    max_delay: float

    @classmethod
    def from_settings(
        cls,
        settings: SimulatorSettings,
    ) -> RetryPolicy:
        """Create a retry policy from simulator settings."""
        return cls(
            max_attempts=settings.retry_max_attempts,
            base_delay=settings.retry_base_delay,
            max_delay=settings.retry_max_delay,
        )


@dataclass(frozen=True, slots=True)
class RetryResult:
    """Final HTTP response and execution statistics."""

    response: httpx.Response
    attempts: int

    @property
    def retries(self) -> int:
        """Return the number of additional attempts."""
        return self.attempts - 1

    @property
    def category(self) -> ResponseCategory:
        """Return the final response classification."""
        return classify_response(self.response)


class RetryExhaustedError(Exception):
    """Raised when retryable transport failures are exhausted."""

    def __init__(
        self,
        error: httpx.RequestError,
        attempts: int,
    ) -> None:
        self.error = error
        self.attempts = attempts

        super().__init__(
            f"HTTP transport failed after {attempts} attempts: {type(error).__name__}"
        )


def parse_retry_after(
    value: str | None,
) -> float | None:
    """Parse Retry-After seconds or an HTTP date."""
    if value is None:
        return None

    value = value.strip()

    if value.isascii() and value.isdigit():
        try:
            return float(int(value))
        except (ValueError, OverflowError):
            return None

    try:
        retry_at = parsedate_to_datetime(value)
    except (ValueError, TypeError, OverflowError):
        return None

    if retry_at is None or retry_at.tzinfo is None:
        return None

    seconds = (retry_at - datetime.now(UTC)).total_seconds()

    return max(0.0, seconds)


class RetryExecutor:
    """Execute retryable HTTP operations asynchronously."""

    def __init__(
        self,
        policy: RetryPolicy,
        *,
        sleep: SleepFunction = asyncio.sleep,
    ) -> None:
        self._policy = policy
        self._sleep = sleep
        self._random = SystemRandom()

    def calculate_delay(
        self,
        attempt: int,
    ) -> float:
        """Calculate capped exponential backoff with full jitter."""
        maximum = min(
            self._policy.max_delay,
            self._policy.base_delay * (2 ** (attempt - 1)),
        )

        return self._random.uniform(0.0, maximum)

    async def execute(
        self,
        operation: HttpOperation,
    ) -> RetryResult:
        """Execute an idempotent operation with bounded retries."""
        attempt = 0

        while True:
            attempt += 1

            try:
                response = await operation()

            except httpx.RequestError as exc:
                if not is_retryable_exception(exc):
                    raise

                if attempt >= self._policy.max_attempts:
                    raise RetryExhaustedError(
                        error=exc,
                        attempts=attempt,
                    ) from exc

                delay = self.calculate_delay(attempt)

                logger.warning(
                    "Retryable transport error: %s; attempt=%d/%d; delay=%.3fs",
                    type(exc).__name__,
                    attempt,
                    self._policy.max_attempts,
                    delay,
                )

                await self._sleep(delay)
                continue

            category = classify_response(response)

            if category != ResponseCategory.RETRYABLE_ERROR:
                return RetryResult(
                    response=response,
                    attempts=attempt,
                )

            if attempt >= self._policy.max_attempts:
                return RetryResult(
                    response=response,
                    attempts=attempt,
                )

            retry_after = parse_retry_after(response.headers.get("Retry-After"))

            delay = self.calculate_delay(attempt)

            if retry_after is not None:
                if retry_after > self._policy.max_delay:
                    logger.warning(
                        "Retry-After exceeds maximum permitted delay; status=%d",
                        response.status_code,
                    )

                    return RetryResult(
                        response=response,
                        attempts=attempt,
                    )

                delay = max(delay, retry_after)

            logger.warning(
                "Retryable HTTP response: %d; attempt=%d/%d; delay=%.3fs",
                response.status_code,
                attempt,
                self._policy.max_attempts,
                delay,
            )

            await self._sleep(delay)
