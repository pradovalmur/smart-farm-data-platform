"""Application service operation results."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RegistrationResult[T]:
    """Represent the outcome of an idempotent registration."""

    entity: T
    created: bool
