"""End-to-end simulator integration tests."""

import json
import shutil
import socket
import subprocess
import sys
from collections.abc import Generator
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from uuid import uuid4

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[2]
API_BASE_URL = "http://localhost:8000"


@dataclass(frozen=True, slots=True)
class IntegrationDataset:
    """Isolated integration test dataset."""

    directory: Path
    cow_one: str
    cow_two: str
    weight_sensor: str
    milk_sensor: str


def execute_sql(
    dataset: IntegrationDataset,
    statement: str,
) -> str:
    """Execute SQL against the local integration database."""
    docker = shutil.which("docker")

    if docker is None:
        raise RuntimeError("Docker executable not found")

    command = [
        docker,
        "compose",
        "exec",
        "-T",
        "postgres",
        "psql",
        "-X",
        "-q",
        "-A",
        "-t",
        "-U",
        "smart_farm",
        "-d",
        "smart_farm",
        "-v",
        "ON_ERROR_STOP=1",
        "-v",
        f"cow_one={dataset.cow_one}",
        "-v",
        f"cow_two={dataset.cow_two}",
        "-v",
        f"weight_sensor={dataset.weight_sensor}",
        "-v",
        f"milk_sensor={dataset.milk_sensor}",
    ]

    result = subprocess.run(  # noqa: S603
        command,
        cwd=PROJECT_ROOT,
        input=statement,
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )

    return result.stdout.strip()


def write_cows(
    dataset: IntegrationDataset,
    first_name: str = "Integration Cow One",
) -> None:
    """Generate the cow reference dataset."""
    table = pa.table(
        {
            "id": pa.array(
                [dataset.cow_one, dataset.cow_two],
                type=pa.string(),
            ),
            "name": pa.array(
                [first_name, "Integration Cow Two"],
                type=pa.string(),
            ),
            "birthdate": pa.array(
                [date(2020, 1, 1), date(2021, 1, 1)],
                type=pa.date32(),
            ),
        }
    )

    pq.write_table(
        table,
        dataset.directory / "cows.parquet",
    )


def write_sensors(dataset: IntegrationDataset) -> None:
    """Generate the sensor reference dataset."""
    table = pa.table(
        {
            "id": pa.array(
                [
                    dataset.weight_sensor,
                    dataset.milk_sensor,
                ],
                type=pa.string(),
            ),
            "unit": pa.array(
                ["kg", "L"],
                type=pa.string(),
            ),
        }
    )

    pq.write_table(
        table,
        dataset.directory / "sensors.parquet",
    )


def write_measurements(
    dataset: IntegrationDataset,
) -> None:
    """Generate valid and invalid sensor measurements."""
    table = pa.table(
        {
            "cow_id": pa.array(
                [
                    dataset.cow_one,
                    dataset.cow_one,
                    dataset.cow_two,
                    dataset.cow_two,
                    dataset.cow_one,
                    dataset.cow_one,
                    dataset.cow_two,
                    dataset.cow_two,
                ],
                type=pa.string(),
            ),
            "sensor_id": pa.array(
                [
                    dataset.weight_sensor,
                    dataset.milk_sensor,
                    dataset.milk_sensor,
                    dataset.weight_sensor,
                    dataset.weight_sensor,
                    dataset.milk_sensor,
                    dataset.weight_sensor,
                    dataset.weight_sensor,
                ],
                type=pa.string(),
            ),
            "timestamp": pa.array(
                [1720605600.0 + index for index in range(8)],
                type=pa.float64(),
            ),
            "value": pa.array(
                [
                    550.0,
                    4.5,
                    0.0,
                    551.0,
                    0.0,
                    -1.0,
                    None,
                    -2.0,
                ],
                type=pa.float64(),
            ),
        }
    )

    pq.write_table(
        table,
        dataset.directory / "measurements.parquet",
    )


@pytest.fixture
def dataset(
    tmp_path: Path,
) -> Generator[IntegrationDataset, None, None]:
    directory = tmp_path / "datasets"
    directory.mkdir()

    dataset = IntegrationDataset(
        directory=directory,
        cow_one=str(uuid4()),
        cow_two=str(uuid4()),
        weight_sensor=str(uuid4()),
        milk_sensor=str(uuid4()),
    )

    write_cows(dataset)
    write_sensors(dataset)
    write_measurements(dataset)

    try:
        yield dataset

    finally:
        execute_sql(
            dataset,
            """
            BEGIN;

            DELETE FROM measurements
            WHERE cow_id IN (
                :'cow_one'::uuid,
                :'cow_two'::uuid
            )
            AND sensor_id IN (
                :'weight_sensor'::uuid,
                :'milk_sensor'::uuid
            );

            DELETE FROM sensors
            WHERE id IN (
                :'weight_sensor'::uuid,
                :'milk_sensor'::uuid
            );

            DELETE FROM cows
            WHERE id IN (
                :'cow_one'::uuid,
                :'cow_two'::uuid
            );

            COMMIT;
            """,
        )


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


def run_cli(
    *arguments: str,
) -> subprocess.CompletedProcess[str]:
    """Execute the actual simulator CLI in a subprocess."""
    command = [
        sys.executable,
        "-m",
        "smart_farm_simulator",
        *arguments,
    ]

    return subprocess.run(  # noqa: S603
        command,
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )


def ingest(
    dataset: IntegrationDataset,
    report_dir: Path,
) -> subprocess.CompletedProcess[str]:
    """Execute ingestion for an isolated dataset."""
    return run_cli(
        "--api-base-url",
        API_BASE_URL,
        "--data-dir",
        str(dataset.directory),
        "--concurrency",
        "4",
        "--batch-size",
        "3",
        "--progress-interval",
        "2",
        "--report-dir",
        str(report_dir),
        "--log-level",
        "INFO",
    )


def read_report(report_dir: Path) -> dict[str, object]:
    """Load the report produced by a CLI execution."""
    reports = list(report_dir.glob("ingestion-*.json"))

    assert len(reports) == 1

    report: dict[str, object] = json.loads(reports[0].read_text(encoding="utf-8"))

    return report


def assert_database_state(
    dataset: IntegrationDataset,
) -> None:
    """Verify persisted records and database constraints."""
    references = execute_sql(
        dataset,
        """
        SELECT
            (
                SELECT COUNT(*)
                FROM cows
                WHERE id IN (
                    :'cow_one'::uuid,
                    :'cow_two'::uuid
                )
            ),
            (
                SELECT COUNT(*)
                FROM sensors
                WHERE id IN (
                    :'weight_sensor'::uuid,
                    :'milk_sensor'::uuid
                )
            );
        """,
    )

    assert references == "2|2"

    measurements = execute_sql(
        dataset,
        """
        SELECT
            COUNT(*),
            COUNT(*) FILTER (WHERE s.unit = 'L'),
            COUNT(*) FILTER (WHERE s.unit = 'kg'),
            COUNT(*) FILTER (
                WHERE s.unit = 'L' AND m.value = 0
            ),
            COUNT(*) FILTER (
                WHERE m.value IS NULL
                   OR m.value < 0
                   OR m.value >= 'Infinity'::double precision
                   OR (s.unit = 'kg' AND m.value = 0)
            ),
            COUNT(*) - COUNT(
                DISTINCT (
                    m.sensor_id,
                    m.cow_id,
                    m.measured_at
                )
            )
        FROM measurements m
        JOIN sensors s ON s.id = m.sensor_id
        WHERE m.cow_id IN (
            :'cow_one'::uuid,
            :'cow_two'::uuid
        )
        AND m.sensor_id IN (
            :'weight_sensor'::uuid,
            :'milk_sensor'::uuid
        );
        """,
    )

    assert measurements == "4|2|2|1|0|0"

    values = execute_sql(
        dataset,
        """
        SELECT
            s.unit,
            m.value
        FROM measurements m
        JOIN sensors s ON s.id = m.sensor_id
        WHERE m.cow_id IN (
            :'cow_one'::uuid,
            :'cow_two'::uuid
        )
        AND m.sensor_id IN (
            :'weight_sensor'::uuid,
            :'milk_sensor'::uuid
        )
        ORDER BY m.measured_at;
        """,
    )

    assert values.splitlines() == [
        "kg|550",
        "L|4.5",
        "L|0",
        "kg|551",
    ]


def test_complete_ingestion_workflow(
    dataset: IntegrationDataset,
    tmp_path: Path,
) -> None:
    """Validate ingestion, persistence, replay and conflicts."""
    first_dir = tmp_path / "first-report"

    first = ingest(dataset, first_dir)

    assert first.returncode == 0, first.stderr
    assert "Status: COMPLETED" in first.stdout
    assert "processed=8/8" in first.stderr

    first_report = read_report(first_dir)

    assert first_report["status"] == "completed"

    summary = first_report["summary"]
    assert isinstance(summary, dict)

    assert summary["processed"] == 12
    assert summary["accepted"] == 8
    assert summary["rejected"] == 4
    assert summary["failed"] == 0
    assert summary["attempts"] == 12
    assert summary["retries"] == 0

    stages = first_report["stages"]
    assert isinstance(stages, dict)

    assert stages["cows"]["created"] == 2
    assert stages["sensors"]["created"] == 2
    assert stages["measurements"]["created"] == 4
    assert stages["measurements"]["rejected"] == 4
    assert stages["measurements"]["existing"] == 0
    assert stages["measurements"]["completion_rate"] == 100.0

    assert_database_state(dataset)

    second_dir = tmp_path / "second-report"

    second = ingest(dataset, second_dir)

    assert second.returncode == 0, second.stderr

    second_report = read_report(second_dir)

    assert second_report["status"] == "completed"

    stages = second_report["stages"]
    assert isinstance(stages, dict)

    assert stages["cows"]["created"] == 0
    assert stages["cows"]["existing"] == 2
    assert stages["sensors"]["created"] == 0
    assert stages["sensors"]["existing"] == 2
    assert stages["measurements"]["created"] == 0
    assert stages["measurements"]["existing"] == 4
    assert stages["measurements"]["rejected"] == 4

    assert_database_state(dataset)

    write_cows(
        dataset,
        first_name="Conflicting Cow Name",
    )

    conflict_dir = tmp_path / "conflict-report"

    conflict = ingest(dataset, conflict_dir)

    assert conflict.returncode == 1
    assert "Status: FAILED" in conflict.stdout
    assert "Measurement ingestion skipped" in conflict.stdout

    conflict_report = read_report(conflict_dir)

    assert conflict_report["status"] == "failed"

    stages = conflict_report["stages"]
    assert isinstance(stages, dict)

    assert stages["cows"]["conflicts"] == 1
    assert stages["measurements"] is None

    assert_database_state(dataset)


@pytest.mark.parametrize(
    "arguments",
    [
        ["--concurrency", "0"],
        ["--concurrency", "1001"],
        ["--limit", "-1"],
        ["--batch-size", "0"],
        ["--progress-interval", "0"],
        ["--api-base-url", "invalid-url"],
    ],
)
def test_invalid_cli_configuration(
    arguments: list[str],
) -> None:
    """Validate real subprocess exit codes."""
    result = run_cli(*arguments)

    assert result.returncode == 2


def test_missing_dataset(tmp_path: Path) -> None:
    """Validate dataset failure with the real API."""
    result = run_cli(
        "--api-base-url",
        API_BASE_URL,
        "--data-dir",
        str(tmp_path / "missing"),
        "--limit",
        "10",
    )

    assert result.returncode == 1
    assert "Dataset error" in result.stderr
    assert "Traceback" not in result.stderr


def test_unavailable_api(tmp_path: Path) -> None:
    """Validate connection failure without stopping Docker."""
    with socket.socket(
        socket.AF_INET,
        socket.SOCK_STREAM,
    ) as unavailable:
        unavailable.bind(("127.0.0.1", 0))
        port = unavailable.getsockname()[1]

        result = run_cli(
            "--api-base-url",
            f"http://127.0.0.1:{port}",
            "--data-dir",
            str(tmp_path),
            "--limit",
            "10",
        )

    assert result.returncode == 1
    assert "API communication failed" in result.stderr
    assert "Traceback" not in result.stderr


def test_reference_only_ingestion(
    dataset: IntegrationDataset,
    tmp_path: Path,
) -> None:
    """Validate reference-only ingestion through the CLI."""
    report_dir = tmp_path / "reference-report"

    result = run_cli(
        "--api-base-url",
        API_BASE_URL,
        "--data-dir",
        str(dataset.directory),
        "--limit",
        "0",
        "--report-dir",
        str(report_dir),
    )

    assert result.returncode == 0, result.stderr

    report = read_report(report_dir)

    assert report["status"] == "completed"

    stages = report["stages"]
    assert isinstance(stages, dict)

    assert stages["cows"]["created"] == 2
    assert stages["sensors"]["created"] == 2
    assert stages["measurements"]["processed"] == 0

    count = execute_sql(
        dataset,
        """
        SELECT COUNT(*)
        FROM measurements
        WHERE cow_id IN (
            :'cow_one'::uuid,
            :'cow_two'::uuid
        );
        """,
    )

    assert count == "0"
