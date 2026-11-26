"""Tests for the simulator module entrypoint."""

import runpy
from unittest.mock import patch

import pytest


@pytest.mark.unit
@pytest.mark.parametrize("exit_code", [0, 1, 2, 130])
def test_module_entrypoint(exit_code: int) -> None:
    with (
        patch(
            "smart_farm_simulator.cli.main",
            return_value=exit_code,
        ) as main,
        pytest.raises(SystemExit) as exc,
    ):
        runpy.run_module(
            "smart_farm_simulator.__main__",
            run_name="__main__",
        )

    assert exc.value.code == exit_code
    main.assert_called_once_with()


@pytest.mark.unit
def test_module_import_does_not_execute_cli() -> None:
    with patch(
        "smart_farm_simulator.cli.main",
    ) as main:
        runpy.run_module(
            "smart_farm_simulator.__main__",
            run_name="test_entrypoint",
        )

    main.assert_not_called()
