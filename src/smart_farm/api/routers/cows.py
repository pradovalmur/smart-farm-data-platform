"""REST API endpoints for cow entities."""

from uuid import UUID

from fastapi import APIRouter, Response, status

from smart_farm.api.dependencies import DatabaseSession
from smart_farm.schemas import (
    CowCreate,
    CowDetailResponse,
    CowResponse,
    MeasurementDetailResponse,
    SensorResponse,
)
from smart_farm.services import CowService, SensorService

router = APIRouter(
    prefix="/cows",
    tags=["Cows"],
)


@router.post(
    "/{cow_id}",
    response_model=CowResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        200: {"description": "Cow already registered"},
        409: {"description": "Conflicting cow registration"},
    },
)
def register_cow(
    cow_id: UUID,
    data: CowCreate,
    response: Response,
    session: DatabaseSession,
) -> CowResponse:
    """Register a cow using idempotent semantics."""
    service = CowService(session)

    result = service.register_with_result(cow_id, data)

    if not result.created:
        response.status_code = status.HTTP_200_OK

    return CowResponse.model_validate(result.entity)


@router.get(
    "/{cow_id}",
    response_model=CowDetailResponse,
    responses={
        404: {"description": "Cow not found"},
    },
)
def get_cow(
    cow_id: UUID,
    session: DatabaseSession,
) -> CowDetailResponse:
    """Retrieve a cow and its latest sensor measurement."""
    service = CowService(session)

    cow = service.get_by_id(cow_id)

    measurement = service.get_latest_measurement(cow_id)

    latest_measurement = None

    if measurement is not None:
        sensor = SensorService(session).get_by_id(measurement.sensor_id)

        sensor_response = SensorResponse.model_validate(sensor)

        latest_measurement = MeasurementDetailResponse(
            id=measurement.id,
            cow_id=measurement.cow_id,
            sensor_id=measurement.sensor_id,
            measured_at=measurement.measured_at,
            value=measurement.value,
            ingested_at=measurement.ingested_at,
            unit=sensor_response.unit,
        )

    return CowDetailResponse(
        id=cow.id,
        name=cow.name,
        birthdate=cow.birthdate,
        latest_measurement=latest_measurement,
    )
