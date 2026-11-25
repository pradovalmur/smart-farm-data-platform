"""Unit tests for cow schemas."""

from datetime import date, timedelta
from uuid import uuid4

import pytest
from pydantic import ValidationError

from smart_farm.models import Cow
from smart_farm.schemas import CowCreate, CowResponse


def test_valid_cow() -> None:
    cow = CowCreate(name="Bella", birthdate=date(2020, 1, 1))

    assert cow.name == "Bella"
    assert cow.birthdate == date(2020, 1, 1)


def test_cow_name_is_trimmed() -> None:
    cow = CowCreate(name="  Bella  ", birthdate=date(2020, 1, 1))

    assert cow.name == "Bella"


@pytest.mark.parametrize("name", ["", "   ", "x" * 256])
def test_invalid_cow_name(name: str) -> None:
    with pytest.raises(ValidationError):
        CowCreate(name=name, birthdate=date(2020, 1, 1))


def test_future_birthdate() -> None:
    with pytest.raises(ValidationError):
        CowCreate(
            name="Bella",
            birthdate=date.today() + timedelta(days=1),
        )


def test_invalid_birthdate() -> None:
    with pytest.raises(ValidationError):
        CowCreate.model_validate({"name": "Bella", "birthdate": "invalid-date"})


def test_missing_cow_name() -> None:
    with pytest.raises(ValidationError):
        CowCreate.model_validate({"birthdate": "2020-01-01"})


def test_unknown_cow_field() -> None:
    with pytest.raises(ValidationError):
        CowCreate.model_validate(
            {
                "name": "Bella",
                "birthdate": "2020-01-01",
                "unknown": "value",
            }
        )


def test_cow_response_from_orm() -> None:
    cow = Cow(
        id=uuid4(),
        name="Bella",
        birthdate=date(2020, 1, 1),
    )

    response = CowResponse.model_validate(cow)

    assert response.id == cow.id
    assert response.name == cow.name
    assert response.birthdate == cow.birthdate
