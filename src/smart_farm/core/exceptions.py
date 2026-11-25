"""Domain exceptions for business rule violations."""


class DomainError(Exception):
    """Base exception for domain errors."""


class EntityNotFoundError(DomainError):
    """Raised when a requested entity does not exist."""


class CowNotFoundError(EntityNotFoundError):
    """Raised when a cow does not exist."""


class SensorNotFoundError(EntityNotFoundError):
    """Raised when a sensor does not exist."""


class ConflictError(DomainError):
    """Raised when an operation conflicts with existing data."""


class CowConflictError(ConflictError):
    """Raised when cow registration conflicts with existing data."""


class SensorConflictError(ConflictError):
    """Raised when sensor registration conflicts with existing data."""


class MeasurementConflictError(ConflictError):
    """Raised when a measurement conflicts with existing data."""


class InvalidMeasurementError(DomainError):
    """Raised when a measurement violates business rules."""
