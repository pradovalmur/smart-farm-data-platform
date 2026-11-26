"""Structured ingestion metrics."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime

from smart_farm_simulator.datasets.schemas import DatasetType
from smart_farm_simulator.ingestion.results import (
    MeasurementIngestionResult,
    RegistrationResult,
)


def percentage(value: int, total: int) -> float:
    """Calculate a percentage safely."""
    if total == 0:
        return 0.0

    return value / total * 100.0


def throughput(records: int, duration: float) -> float:
    """Calculate records processed per second."""
    if duration <= 0:
        return 0.0

    return records / duration


@dataclass(frozen=True, slots=True)
class StageMetrics:
    """Immutable metrics for an ingestion stage."""

    dataset: DatasetType
    expected: int
    processed: int
    created: int
    existing: int
    rejected: int
    conflicts: int
    not_found: int
    serialization_errors: int
    transport_errors: int
    http_errors: int
    attempts: int
    retries: int
    duration_seconds: float

    @classmethod
    def from_registration(
        cls,
        result: RegistrationResult,
        expected: int,
        duration_seconds: float,
    ) -> StageMetrics:
        """Create metrics from reference registration."""
        return cls(
            dataset=result.dataset,
            expected=expected,
            processed=result.total,
            created=result.created,
            existing=result.existing,
            rejected=result.rejected,
            conflicts=result.conflicts,
            not_found=0,
            serialization_errors=result.serialization_errors,
            transport_errors=result.transport_errors,
            http_errors=result.http_errors,
            attempts=result.attempts,
            retries=result.retries,
            duration_seconds=duration_seconds,
        )

    @classmethod
    def from_measurements(
        cls,
        result: MeasurementIngestionResult,
        expected: int,
        duration_seconds: float,
    ) -> StageMetrics:
        """Create metrics from measurement ingestion."""
        return cls(
            dataset=DatasetType.MEASUREMENTS,
            expected=expected,
            processed=result.total,
            created=result.created,
            existing=result.existing,
            rejected=result.rejected,
            conflicts=result.conflicts,
            not_found=result.not_found,
            serialization_errors=result.serialization_errors,
            transport_errors=result.transport_errors,
            http_errors=result.http_errors,
            attempts=result.attempts,
            retries=result.retries,
            duration_seconds=duration_seconds,
        )

    @property
    def accepted(self) -> int:
        """Return accepted records."""
        return self.created + self.existing

    @property
    def failed(self) -> int:
        """Return unexpected operational failures."""
        return (
            self.conflicts
            + self.not_found
            + self.serialization_errors
            + self.transport_errors
            + self.http_errors
        )

    @property
    def accounted_for(self) -> int:
        """Return records with a final outcome."""
        return self.accepted + self.rejected + self.failed

    @property
    def acceptance_rate(self) -> float:
        """Return the acceptance percentage."""
        return percentage(self.accepted, self.processed)

    @property
    def rejection_rate(self) -> float:
        """Return the business rejection percentage."""
        return percentage(self.rejected, self.processed)

    @property
    def failure_rate(self) -> float:
        """Return the operational failure percentage."""
        return percentage(self.failed, self.processed)

    @property
    def completion_rate(self) -> float:
        """Return the percentage of expected records processed."""
        if self.expected == 0:
            return 100.0 if self.processed == 0 else 0.0

        return percentage(self.processed, self.expected)

    @property
    def throughput(self) -> float:
        """Return processed records per second."""
        return throughput(
            self.processed,
            self.duration_seconds,
        )

    @property
    def is_successful(self) -> bool:
        """Determine whether the stage completed successfully."""
        if self.failed != 0:
            return False

        if self.processed != self.expected:
            return False

        if self.accounted_for != self.processed:
            return False

        if self.dataset != DatasetType.MEASUREMENTS:
            return self.rejected == 0

        return True

    def to_dict(self) -> dict[str, object]:
        """Return JSON-compatible stage metrics."""
        data: dict[str, object] = asdict(self)

        data.update(
            {
                "accepted": self.accepted,
                "failed": self.failed,
                "accounted_for": self.accounted_for,
                "acceptance_rate": self.acceptance_rate,
                "rejection_rate": self.rejection_rate,
                "failure_rate": self.failure_rate,
                "completion_rate": self.completion_rate,
                "throughput": self.throughput,
                "is_successful": self.is_successful,
            }
        )

        return data


@dataclass(frozen=True, slots=True)
class IngestionReport:
    """Consolidated ingestion execution report."""

    execution_id: str
    started_at: datetime
    finished_at: datetime
    duration_seconds: float
    cows: StageMetrics
    sensors: StageMetrics
    measurements: StageMetrics | None

    @property
    def stages(self) -> tuple[StageMetrics, ...]:
        """Return all executed stages."""
        if self.measurements is None:
            return self.cows, self.sensors

        return self.cows, self.sensors, self.measurements

    @property
    def total_processed(self) -> int:
        return sum(stage.processed for stage in self.stages)

    @property
    def total_accepted(self) -> int:
        return sum(stage.accepted for stage in self.stages)

    @property
    def total_rejected(self) -> int:
        return sum(stage.rejected for stage in self.stages)

    @property
    def total_failed(self) -> int:
        return sum(stage.failed for stage in self.stages)

    @property
    def total_attempts(self) -> int:
        return sum(stage.attempts for stage in self.stages)

    @property
    def total_retries(self) -> int:
        return sum(stage.retries for stage in self.stages)

    @property
    def throughput(self) -> float:
        return throughput(
            self.total_processed,
            self.duration_seconds,
        )

    @property
    def is_successful(self) -> bool:
        """Determine whether all required stages succeeded."""
        return self.measurements is not None and all(
            stage.is_successful for stage in self.stages
        )

    @property
    def status(self) -> str:
        """Return the overall execution status."""
        return "completed" if self.is_successful else "failed"

    def to_dict(self) -> dict[str, object]:
        """Return a JSON-compatible consolidated report."""
        return {
            "execution_id": self.execution_id,
            "status": self.status,
            "started_at": self.started_at.isoformat(),
            "finished_at": self.finished_at.isoformat(),
            "duration_seconds": self.duration_seconds,
            "summary": {
                "processed": self.total_processed,
                "accepted": self.total_accepted,
                "rejected": self.total_rejected,
                "failed": self.total_failed,
                "attempts": self.total_attempts,
                "retries": self.total_retries,
                "throughput": self.throughput,
            },
            "stages": {
                "cows": self.cows.to_dict(),
                "sensors": self.sensors.to_dict(),
                "measurements": (
                    self.measurements.to_dict()
                    if self.measurements is not None
                    else None
                ),
            },
        }
