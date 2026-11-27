"""REST API endpoints for analytical reporting."""

import logging
from datetime import date
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy.exc import InterfaceError, OperationalError, TimeoutError

from smart_farm.core.config import get_reporting_settings
from smart_farm.database.reporting import reporting_session
from smart_farm.reporting.validation import validate_report_date
from smart_farm.repositories.reporting import ReportingRepository
from smart_farm.schemas.reporting import DailyReportResponse
from smart_farm.services.health_indicators import HealthIndicatorService
from smart_farm.services.reporting import ReportingService

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/reports",
    tags=["Reporting"],
)


@router.get(
    "/daily",
    response_model=DailyReportResponse,
    responses={
        503: {"description": "Reporting database unavailable"},
    },
)
def get_daily_report(
    report_date: Annotated[
        str,
        Query(
            alias="date",
            pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
            description="UTC reporting date in YYYY-MM-DD format",
            examples=["2024-07-10"],
        ),
    ],
) -> DailyReportResponse:
    """Generate a consolidated daily report for a selected date."""
    try:
        selected_date = validate_report_date(date.fromisoformat(report_date))
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(error),
        ) from error

    try:
        with reporting_session() as session:
            service = ReportingService(
                repository=ReportingRepository(session),
                health_service=HealthIndicatorService(get_reporting_settings()),
            )

            report = service.generate_daily_report(selected_date)

    except (OperationalError, InterfaceError, TimeoutError) as error:
        logger.warning("Reporting database unavailable")

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Reporting database unavailable",
        ) from error

    return DailyReportResponse.model_validate(report)
