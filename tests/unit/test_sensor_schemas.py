"""Unit tests for sensor schemas."""

from uuid import uuid4

import pytest
from pydantic import ValidationError

from smart_farm.models import Sensor
from smart_farm.schemas import (
    SensorCreate,
    SensorResponse,
    SensorUnit,
)


@pytest.mark.parametrize("unit", ["kg", "L"])
def test_valid_sensor_unit(unit: SensorUnit) -> None:
    sensor = SensorCreate(unit=unit)

    assert sensor.unit == unit


@pytest.mark.parametrize(
    "unit",
    ["KG", "l", "g", "ml", "", None, 123],
)
def test_invalid_sensor_unit(unit: object) -> None:
    with pytest.raises(ValidationError):
        SensorCreate.model_validate({"unit": unit})


def test_missing_sensor_unit() -> None:
    with pytest.raises(ValidationError):
        SensorCreate.model_validate({})


def test_unknown_sensor_field() -> None:
    with pytest.raises(ValidationError):
        SensorCreate.model_validate({"unit": "kg", "unknown": "value"})


def test_sensor_response_from_orm() -> None:
    sensor = Sensor(id=uuid4(), unit="kg")

    response = SensorResponse.model_validate(sensor)

    assert response.id == sensor.id
    assert response.unit == sensor.unit
