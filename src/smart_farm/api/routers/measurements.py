"""REST API endpoints for sensor measurements."""

from fastapi import APIRouter, Response, status

from smart_farm.api.dependencies import DatabaseSession
from smart_farm.schemas import (
    MeasurementCreate,
    MeasurementResponse,
)
from smart_farm.services import MeasurementService

router = APIRouter(
    prefix="/measurements",
    tags=["Measurements"],
)


@router.post(
    "",
    response_model=MeasurementResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        200: {
            "model": MeasurementResponse,
            "description": "Measurement already registered",
        },
        404: {"description": "Cow or sensor not found"},
        409: {"description": "Conflicting measurement"},
        422: {"description": "Invalid measurement"},
    },
)
def register_measurement(
    data: MeasurementCreate,
    response: Response,
    session: DatabaseSession,
) -> MeasurementResponse:
    """Register an individual sensor measurement."""
    service = MeasurementService(session)

    result = service.register_with_result(data)

    if not result.created:
        response.status_code = status.HTTP_200_OK

    return MeasurementResponse.model_validate(result.entity)
