"""HTTP exception handlers for domain errors."""

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from smart_farm.core.exceptions import (
    ConflictError,
    EntityNotFoundError,
    InvalidMeasurementError,
)


async def not_found_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    """Convert entity not found errors into HTTP 404."""
    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content={"detail": str(exc)},
    )


async def conflict_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    """Convert domain conflicts into HTTP 409."""
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={"detail": str(exc)},
    )


async def invalid_measurement_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    """Convert invalid measurement errors into HTTP 422."""
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content={"detail": str(exc)},
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Register application exception handlers."""
    app.add_exception_handler(
        EntityNotFoundError,
        not_found_handler,
    )
    app.add_exception_handler(
        ConflictError,
        conflict_handler,
    )
    app.add_exception_handler(
        InvalidMeasurementError,
        invalid_measurement_handler,
    )
