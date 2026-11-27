"""Server-rendered reporting dashboard."""

import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from smart_farm.api.routers.reporting import get_daily_report
from smart_farm.reporting.validation import MAX_REPORT_DATE, MIN_REPORT_DATE

templates = Jinja2Templates(directory=Path(__file__).resolve().parents[1] / "templates")

router = APIRouter(tags=["Dashboard"])


@router.get(
    "/dashboard",
    response_class=HTMLResponse,
    include_in_schema=False,
)
def dashboard(
    request: Request,
    report_date: Annotated[str | None, Query(alias="date")] = None,
) -> HTMLResponse:
    """Render the daily herd reporting dashboard."""
    if report_date is None:
        report_date = (datetime.now(UTC).date() - timedelta(days=1)).isoformat()

    context = {
        "selected_date": report_date,
        "min_date": MIN_REPORT_DATE.isoformat(),
        "max_date": MAX_REPORT_DATE.isoformat(),
    }

    try:
        if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", report_date) is None:
            raise HTTPException(
                status_code=422,
                detail="Report date must use YYYY-MM-DD format",
            )

        report = get_daily_report(report_date)
    except HTTPException as error:
        return templates.TemplateResponse(
            request=request,
            name="dashboard.html",
            context={
                **context,
                "report": None,
                "error": error.detail,
            },
            status_code=error.status_code,
        )

    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={
            **context,
            "report": report,
            "error": None,
        },
    )
