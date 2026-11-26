"""REST API endpoints for sensor entities."""

from uuid import UUID

from fastapi import APIRouter, Response, status

from smart_farm.api.dependencies import DatabaseSession
from smart_farm.schemas import SensorCreate, SensorResponse
from smart_farm.services import SensorService

router = APIRouter(
    prefix="/sensors",
    tags=["Sensors"],
)


@router.post(
    "/{sensor_id}",
    response_model=SensorResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        200: {
            "model": SensorResponse,
            "description": "Sensor already registered",
        },
        409: {"description": "Conflicting sensor registration"},
    },
)
def register_sensor(
    sensor_id: UUID,
    data: SensorCreate,
    response: Response,
    session: DatabaseSession,
) -> SensorResponse:
    """Register a sensor using idempotent semantics."""
    service = SensorService(session)

    result = service.register_with_result(sensor_id, data)

    if not result.created:
        response.status_code = status.HTTP_200_OK

    return SensorResponse.model_validate(result.entity)


@router.get(
    "/{sensor_id}",
    response_model=SensorResponse,
    responses={
        404: {"description": "Sensor not found"},
    },
)
def get_sensor(
    sensor_id: UUID,
    session: DatabaseSession,
) -> SensorResponse:
    """Retrieve a registered sensor."""
    service = SensorService(session)

    sensor = service.get_by_id(sensor_id)

    return SensorResponse.model_validate(sensor)
