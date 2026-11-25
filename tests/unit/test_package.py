import pytest

import smart_farm


@pytest.mark.unit
def test_package_is_importable() -> None:
    assert smart_farm.__name__ == "smart_farm"
