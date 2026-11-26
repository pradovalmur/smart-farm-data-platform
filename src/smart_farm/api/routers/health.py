"""Application readiness health check."""

import logging

from fastapi import APIRouter, Response, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from smart_farm.api.dependencies import DatabaseSession

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/health",
    tags=["Health"],
)


@router.get(
    "/ready",
    responses={
        503: {"description": "Application not ready"},
    },
)
def readiness(
    response: Response,
    session: DatabaseSession,
) -> dict[str, str]:
    """Check application readiness and database connectivity."""
    try:
        session.execute(text("SELECT 1"))

    except SQLAlchemyError:
        logger.warning("Database readiness check failed")

        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

        return {
            "status": "not_ready",
            "database": "unavailable",
        }

    return {
        "status": "ready",
        "database": "available",
    }
