"""Tests for simulator CLI execution orchestration."""

import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from smart_farm_simulator.cli import (
    EXIT_FAILURE,
    EXIT_SUCCESS,
    execute,
)
from smart_farm_simulator.config import SimulatorSettings
from smart_farm_simulator.datasets.schemas import DatasetType
from smart_farm_simulator.ingestion.results import (
    MeasurementIngestionResult,
    RegistrationResult,
)
from smart_farm_simulator.reporting.metrics import (
    IngestionReport,
    StageMetrics,
)


@pytest.fixture
def settings(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> SimulatorSettings:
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

    return SimulatorSettings(
        data_dir=tmp_path,
        batch_size=1000,
        ingestion_concurrency=20,
    )


@pytest.fixture
def report() -> IngestionReport:
    started = datetime(2026, 11, 26, tzinfo=UTC)

    return IngestionReport(
        execution_id="cli-test-execution",
        started_at=started,
        finished_at=started + timedelta(seconds=3),
        duration_seconds=3.0,
        cows=StageMetrics.from_registration(
            RegistrationResult(
                dataset=DatasetType.COWS,
                total=128,
                existing=128,
                attempts=128,
            ),
            expected=128,
            duration_seconds=0.5,
        ),
        sensors=StageMetrics.from_registration(
            RegistrationResult(
                dataset=DatasetType.SENSORS,
                total=200,
                existing=200,
                attempts=200,
            ),
            expected=200,
            duration_seconds=0.5,
        ),
        measurements=StageMetrics.from_measurements(
            MeasurementIngestionResult(
                total=1000,
                existing=976,
                rejected=24,
                attempts=1000,
            ),
            expected=1000,
            duration_seconds=2.0,
        ),
    )


@pytest.fixture
def client() -> MagicMock:
    client = MagicMock()

    client.__aenter__.return_value = client
    client.__aexit__.return_value = False
    client.check_readiness = AsyncMock(return_value=httpx.Response(200))

    return client


@pytest.mark.unit
async def test_successful_execution(
    settings: SimulatorSettings,
    report: IngestionReport,
    client: MagicMock,
    capsys: pytest.CaptureFixture[str],
) -> None:
    with (
        patch(
            "smart_farm_simulator.cli.SmartFarmClient",
            return_value=client,
        ),
        patch(
            "smart_farm_simulator.cli.run_reported_ingestion",
            new_callable=AsyncMock,
            return_value=report,
        ) as ingestion,
    ):
        result = await execute(
            settings,
            limit=1000,
            progress_interval=200,
            report_dir=None,
        )

    assert result == EXIT_SUCCESS

    client.check_readiness.assert_awaited_once()
    client.__aenter__.assert_awaited_once()
    client.__aexit__.assert_awaited_once()
    ingestion.assert_awaited_once()

    assert ingestion.call_args.kwargs == {
        "limit": 1000,
        "progress_interval": 200,
    }

    output = capsys.readouterr().out

    assert "Status: COMPLETED" in output
    assert "Total processed: 1,328" in output
    assert "Total rejected: 24" in output


@pytest.mark.unit
async def test_execution_with_json_export(
    settings: SimulatorSettings,
    report: IngestionReport,
    client: MagicMock,
    tmp_path: Path,
) -> None:
    destination = tmp_path / "reports"

    with (
        patch(
            "smart_farm_simulator.cli.SmartFarmClient",
            return_value=client,
        ),
        patch(
            "smart_farm_simulator.cli.run_reported_ingestion",
            new_callable=AsyncMock,
            return_value=report,
        ),
    ):
        result = await execute(
            settings,
            limit=1000,
            progress_interval=200,
            report_dir=destination,
        )

    assert result == EXIT_SUCCESS

    path = destination / "ingestion-cli-test-execution.json"

    assert path.is_file()

    data = json.loads(path.read_text(encoding="utf-8"))

    assert data == report.to_dict()


@pytest.mark.unit
async def test_failed_execution_report(
    settings: SimulatorSettings,
    report: IngestionReport,
    client: MagicMock,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    failed = replace(
        report,
        measurements=None,
    )

    destination = tmp_path / "reports"

    with (
        patch(
            "smart_farm_simulator.cli.SmartFarmClient",
            return_value=client,
        ),
        patch(
            "smart_farm_simulator.cli.run_reported_ingestion",
            new_callable=AsyncMock,
            return_value=failed,
        ),
    ):
        result = await execute(
            settings,
            limit=1000,
            progress_interval=200,
            report_dir=destination,
        )

    assert result == EXIT_FAILURE

    output = capsys.readouterr().out

    assert "Status: FAILED" in output
    assert "Measurement ingestion skipped" in output

    path = destination / "ingestion-cli-test-execution.json"

    data = json.loads(path.read_text(encoding="utf-8"))

    assert data["status"] == "failed"
    assert data["stages"]["measurements"] is None


@pytest.mark.unit
async def test_readiness_failure_blocks_ingestion(
    settings: SimulatorSettings,
    client: MagicMock,
) -> None:
    client.check_readiness.side_effect = httpx.ConnectError("API unavailable")

    with (
        patch(
            "smart_farm_simulator.cli.SmartFarmClient",
            return_value=client,
        ),
        patch(
            "smart_farm_simulator.cli.run_reported_ingestion",
            new_callable=AsyncMock,
        ) as ingestion,
        pytest.raises(httpx.ConnectError),
    ):
        await execute(
            settings,
            limit=1000,
            progress_interval=200,
            report_dir=None,
        )

    ingestion.assert_not_awaited()
    client.__aexit__.assert_awaited_once()


@pytest.mark.unit
async def test_export_failure(
    settings: SimulatorSettings,
    report: IngestionReport,
    client: MagicMock,
    tmp_path: Path,
) -> None:
    destination = tmp_path / "reports"
    destination.write_text(
        "Not a directory",
        encoding="utf-8",
    )

    with (
        patch(
            "smart_farm_simulator.cli.SmartFarmClient",
            return_value=client,
        ),
        patch(
            "smart_farm_simulator.cli.run_reported_ingestion",
            new_callable=AsyncMock,
            return_value=report,
        ),
        pytest.raises(OSError),
    ):
        await execute(
            settings,
            limit=1000,
            progress_interval=200,
            report_dir=destination,
        )

    client.__aexit__.assert_awaited_once()
