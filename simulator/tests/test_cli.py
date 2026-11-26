"""Unit tests for the simulator command-line interface."""

import argparse
import logging
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from pydantic_settings import SettingsError

from smart_farm_simulator.cli import (
    EXIT_CONFIGURATION_ERROR,
    EXIT_FAILURE,
    EXIT_INTERRUPTED,
    EXIT_SUCCESS,
    build_parser,
    build_settings,
    configure_logging,
    main,
    non_negative_integer,
    positive_integer,
)
from smart_farm_simulator.datasets.reader import DatasetReadError


@pytest.fixture(autouse=True)
def isolated_environment(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.chdir(tmp_path)

    for variable in (
        "API_BASE_URL",
        "DATA_DIR",
        "BATCH_SIZE",
        "INGESTION_CONCURRENCY",
        "HTTP_TIMEOUT",
        "HTTP_CONNECT_TIMEOUT",
        "RETRY_MAX_ATTEMPTS",
        "RETRY_BASE_DELAY",
        "RETRY_MAX_DELAY",
    ):
        monkeypatch.delenv(variable, raising=False)


@pytest.mark.unit
@pytest.mark.parametrize(
    ("value", "expected"),
    [("1", 1), ("20", 20), ("1000", 1000)],
)
def test_positive_integer(
    value: str,
    expected: int,
) -> None:
    assert positive_integer(value) == expected


@pytest.mark.unit
@pytest.mark.parametrize("value", ["0", "-1", "abc", "1.5"])
def test_invalid_positive_integer(value: str) -> None:
    with pytest.raises(argparse.ArgumentTypeError):
        positive_integer(value)


@pytest.mark.unit
@pytest.mark.parametrize(
    ("value", "expected"),
    [("0", 0), ("1", 1), ("1000", 1000)],
)
def test_non_negative_integer(
    value: str,
    expected: int,
) -> None:
    assert non_negative_integer(value) == expected


@pytest.mark.unit
@pytest.mark.parametrize("value", ["-1", "abc", "1.5"])
def test_invalid_non_negative_integer(value: str) -> None:
    with pytest.raises(argparse.ArgumentTypeError):
        non_negative_integer(value)


@pytest.mark.unit
def test_default_arguments() -> None:
    arguments = build_parser().parse_args([])

    assert arguments.api_base_url is None
    assert arguments.data_dir is None
    assert arguments.concurrency is None
    assert arguments.batch_size is None
    assert arguments.limit is None
    assert arguments.report_dir is None
    assert arguments.progress_interval == 10000
    assert arguments.log_level == "INFO"


@pytest.mark.unit
def test_default_settings() -> None:
    settings = build_settings(build_parser().parse_args([]))

    assert str(settings.api_base_url) == "http://localhost:8000/"
    assert settings.data_dir == Path("../cow_data")
    assert settings.ingestion_concurrency == 20
    assert settings.batch_size == 1000


@pytest.mark.unit
def test_cli_settings_overrides(tmp_path: Path) -> None:
    arguments = build_parser().parse_args(
        [
            "--api-base-url",
            "http://smart-farm.test:9000",
            "--data-dir",
            str(tmp_path / "datasets"),
            "--concurrency",
            "50",
            "--batch-size",
            "2000",
        ]
    )

    settings = build_settings(arguments)

    assert str(settings.api_base_url) == ("http://smart-farm.test:9000/")
    assert settings.data_dir == (tmp_path / "datasets")
    assert settings.ingestion_concurrency == 50
    assert settings.batch_size == 2000


@pytest.mark.unit
def test_environment_settings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("INGESTION_CONCURRENCY", "35")
    monkeypatch.setenv("BATCH_SIZE", "500")

    settings = build_settings(build_parser().parse_args([]))

    assert settings.ingestion_concurrency == 35
    assert settings.batch_size == 500


@pytest.mark.unit
def test_dotenv_settings(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text(
        "INGESTION_CONCURRENCY=25\nBATCH_SIZE=500\n",
        encoding="utf-8",
    )

    settings = build_settings(build_parser().parse_args([]))

    assert settings.ingestion_concurrency == 25
    assert settings.batch_size == 500


@pytest.mark.unit
def test_configuration_precedence(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    (tmp_path / ".env").write_text(
        "INGESTION_CONCURRENCY=10\nBATCH_SIZE=100\n",
        encoding="utf-8",
    )

    monkeypatch.setenv("INGESTION_CONCURRENCY", "30")
    monkeypatch.setenv("BATCH_SIZE", "500")

    arguments = build_parser().parse_args(["--concurrency", "50"])

    settings = build_settings(arguments)

    assert settings.ingestion_concurrency == 50
    assert settings.batch_size == 500


@pytest.mark.unit
@pytest.mark.parametrize(
    "arguments",
    [
        ["--concurrency", "0"],
        ["--batch-size", "-1"],
        ["--limit", "-1"],
        ["--progress-interval", "0"],
        ["--log-level", "INVALID"],
        ["--unknown-option"],
        ["--concur", "20"],
    ],
)
def test_invalid_arguments(arguments: list[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(arguments)

    assert exc.value.code == EXIT_CONFIGURATION_ERROR


@pytest.mark.unit
def test_help(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--help"])

    assert exc.value.code == EXIT_SUCCESS

    output = capsys.readouterr().out

    assert "smart-farm-simulator" in output
    assert "--concurrency" in output
    assert "--limit" in output
    assert "--report-dir" in output


@pytest.mark.unit
@pytest.mark.parametrize(
    "arguments",
    [
        ["--concurrency", "1001"],
        ["--batch-size", "100001"],
        ["--api-base-url", "invalid-url"],
    ],
)
def test_invalid_configuration(
    arguments: list[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    assert main(arguments) == EXIT_CONFIGURATION_ERROR
    assert "Invalid simulator configuration" in caplog.text


@pytest.mark.unit
def test_settings_loading_error(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with patch(
        "smart_farm_simulator.cli.build_settings",
        side_effect=SettingsError("Settings unavailable"),
    ):
        result = main([])

    assert result == EXIT_CONFIGURATION_ERROR
    assert "Invalid simulator configuration" in caplog.text


@pytest.mark.unit
def test_configure_logging() -> None:
    with (
        patch("logging.basicConfig") as configure,
        patch("logging.getLogger") as get_logger,
    ):
        configure_logging("DEBUG")

    configure.assert_called_once_with(
        level="DEBUG",
        format="%(asctime)s %(levelname)s %(message)s",
    )

    assert get_logger.call_count == 2

    get_logger.return_value.setLevel.assert_called_with(logging.WARNING)


@pytest.mark.unit
@pytest.mark.parametrize(
    "exit_code",
    [EXIT_SUCCESS, EXIT_FAILURE],
)
def test_main_execution(exit_code: int, tmp_path: Path) -> None:
    with patch(
        "smart_farm_simulator.cli.execute",
        new_callable=AsyncMock,
        return_value=exit_code,
    ) as execute:
        result = main(
            [
                "--limit",
                "1000",
                "--progress-interval",
                "200",
                "--report-dir",
                str(tmp_path / "reports"),
            ]
        )

    assert result == exit_code

    execute.assert_awaited_once()

    assert execute.call_args.kwargs == {
        "limit": 1000,
        "progress_interval": 200,
        "report_dir": (tmp_path / "reports"),
    }


@pytest.mark.unit
def test_keyboard_interrupt(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with patch(
        "smart_farm_simulator.cli.execute",
        new_callable=AsyncMock,
        side_effect=KeyboardInterrupt,
    ):
        result = main([])

    assert result == EXIT_INTERRUPTED
    assert "Simulator execution interrupted" in caplog.text


@pytest.mark.unit
@pytest.mark.parametrize(
    ("error", "message"),
    [
        (
            httpx.ConnectError("Connection unavailable"),
            "API communication failed",
        ),
        (
            httpx.HTTPStatusError(
                "Service unavailable",
                request=httpx.Request(
                    "GET",
                    "http://localhost:8000/health/ready",
                ),
                response=httpx.Response(503),
            ),
            "API returned unexpected HTTP status: 503",
        ),
        (
            DatasetReadError("Dataset unavailable"),
            "Dataset error",
        ),
        (
            PermissionError("Permission denied"),
            "Filesystem error",
        ),
    ],
)
def test_known_execution_errors(
    error: Exception,
    message: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    with patch(
        "smart_farm_simulator.cli.execute",
        new_callable=AsyncMock,
        side_effect=error,
    ):
        result = main([])

    assert result == EXIT_FAILURE
    assert message in caplog.text

    assert "Traceback" not in caplog.text


@pytest.mark.unit
def test_debug_error_details(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with (
        caplog.at_level(logging.DEBUG),
        patch(
            "smart_farm_simulator.cli.execute",
            new_callable=AsyncMock,
            side_effect=httpx.ConnectError("Connection unavailable"),
        ),
    ):
        result = main(["--log-level", "DEBUG"])

    assert result == EXIT_FAILURE
    assert "Communication error details" in caplog.text
    assert "Traceback" in caplog.text


@pytest.mark.unit
def test_unexpected_execution_error(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with patch(
        "smart_farm_simulator.cli.execute",
        new_callable=AsyncMock,
        side_effect=RuntimeError("Unexpected failure"),
    ):
        result = main([])

    assert result == EXIT_FAILURE
    assert "Unexpected simulator execution failure" in caplog.text
    assert "Traceback" in caplog.text
