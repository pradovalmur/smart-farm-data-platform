"""Result models for reference entity registration."""

from dataclasses import dataclass

from smart_farm_simulator.datasets.schemas import DatasetType


@dataclass(slots=True)
class RegistrationResult:
    """Track registration outcomes for a source dataset."""

    dataset: DatasetType
    total: int = 0
    created: int = 0
    existing: int = 0
    rejected: int = 0
    conflicts: int = 0
    serialization_errors: int = 0
    transport_errors: int = 0
    http_errors: int = 0
    attempts: int = 0
    retries: int = 0

    @property
    def successful(self) -> int:
        """Return the number of successfully registered entities."""
        return self.created + self.existing

    @property
    def failed(self) -> int:
        """Return the number of failed registrations."""
        return (
            self.rejected
            + self.conflicts
            + self.serialization_errors
            + self.transport_errors
            + self.http_errors
        )

    @property
    def is_successful(self) -> bool:
        """Determine whether every source record was registered."""
        return self.failed == 0 and self.successful == self.total


@dataclass(frozen=True, slots=True)
class ReferenceRegistrationResult:
    """Combined cow and sensor registration results."""

    cows: RegistrationResult
    sensors: RegistrationResult

    @property
    def total(self) -> int:
        return self.cows.total + self.sensors.total

    @property
    def successful(self) -> int:
        return self.cows.successful + self.sensors.successful

    @property
    def failed(self) -> int:
        return self.cows.failed + self.sensors.failed

    @property
    def retries(self) -> int:
        return self.cows.retries + self.sensors.retries

    @property
    def is_successful(self) -> bool:
        return self.cows.is_successful and self.sensors.is_successful


@dataclass(slots=True)
class MeasurementIngestionResult:
    """Track measurement ingestion outcomes."""

    total: int = 0
    created: int = 0
    existing: int = 0
    rejected: int = 0
    conflicts: int = 0
    not_found: int = 0
    serialization_errors: int = 0
    transport_errors: int = 0
    http_errors: int = 0
    attempts: int = 0
    retries: int = 0

    @property
    def accepted(self) -> int:
        """Return the number of accepted measurements."""
        return self.created + self.existing

    @property
    def failed(self) -> int:
        """Return the number of unexpected ingestion failures."""
        return (
            self.conflicts
            + self.not_found
            + self.serialization_errors
            + self.transport_errors
            + self.http_errors
        )

    @property
    def accounted_for(self) -> int:
        """Return the number of records with a final outcome."""
        return self.accepted + self.rejected + self.failed

    @property
    def is_successful(self) -> bool:
        """Determine whether ingestion completed without failures."""
        return self.failed == 0 and self.accounted_for == self.total
