"""Unit tests for ingestion progress reporting."""

import logging
from unittest.mock import patch

import pytest

from smart_farm_simulator.reporting.progress import (
    ProgressReporter,
)


@pytest.mark.unit
def test_negative_expected_count() -> None:
    with pytest.raises(
        ValueError,
        match="Expected count cannot be negative",
    ):
        ProgressReporter(expected=-1)


@pytest.mark.unit
@pytest.mark.parametrize("interval", [0, -1])
def test_invalid_progress_interval(interval: int) -> None:
    with pytest.raises(
        ValueError,
        match="Progress interval must be positive",
    ):
        ProgressReporter(
            expected=1000,
            interval=interval,
        )


@pytest.mark.unit
def test_progress_at_configured_interval(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with patch(
        "smart_farm_simulator.reporting.progress.perf_counter",
        side_effect=[100.0, 102.0],
    ):
        reporter = ProgressReporter(
            expected=1000,
            interval=200,
        )

        with caplog.at_level(logging.INFO):
            reporter(199)

            assert not caplog.records

            reporter(200)

    assert len(caplog.records) == 1
    assert "processed=200/1000" in caplog.text
    assert "completion=20.00%" in caplog.text
    assert "elapsed=2.00s" in caplog.text
    assert "throughput=100.00 records/s" in caplog.text


@pytest.mark.unit
def test_final_progress_outside_interval(
    caplog: pytest.LogCaptureFixture,
) -> None:
    reporter = ProgressReporter(
        expected=1050,
        interval=1000,
    )

    with caplog.at_level(logging.INFO):
        reporter(1049)
        reporter(1050)

    assert len(caplog.records) == 1
    assert "processed=1050/1050" in caplog.text
    assert "completion=100.00%" in caplog.text


@pytest.mark.unit
def test_progress_multiple_intervals(
    caplog: pytest.LogCaptureFixture,
) -> None:
    reporter = ProgressReporter(
        expected=10,
        interval=3,
    )

    with caplog.at_level(logging.INFO):
        for processed in range(1, 11):
            reporter(processed)

    assert len(caplog.records) == 4

    for record, processed in zip(
        caplog.records,
        [3, 6, 9, 10],
        strict=True,
    ):
        assert f"processed={processed}/10" in record.message
