"""Tests for CLI subcommands including quality-report."""

from unittest.mock import AsyncMock, patch

import pytest

from fin_prediction.cli.app import app
from fin_prediction.data.storage.repository import get_ticker_coverage


def test_quality_report_command_registered() -> None:
    """Verify quality-report command is registered in the Typer app."""
    cmd_names = [cmd.name for cmd in app.registered_commands]
    assert "quality-report" in cmd_names
    assert "ingest" in cmd_names


def test_ingest_command_registered() -> None:
    """Verify ingest command is still registered."""
    cmd_names = [cmd.name for cmd in app.registered_commands]
    assert "ingest" in cmd_names


@pytest.mark.asyncio
async def test_get_ticker_coverage_returns_available_at() -> None:
    """Verify get_ticker_coverage returns available_at fields for D-06."""
    mock_session = AsyncMock()
    mock_session.execute = AsyncMock()

    mock_result_total = AsyncMock()
    mock_result_total.scalar.return_value = 10
    mock_result_present = AsyncMock()
    mock_result_present.scalar.return_value = 8
    mock_result_gap = AsyncMock()
    mock_result_gap.scalar.return_value = 2
    mock_result_min = AsyncMock()
    mock_result_min.scalar.return_value = None
    mock_result_max = AsyncMock()
    mock_result_max.scalar.return_value = None
    mock_result_avail_min = AsyncMock()
    mock_result_avail_min.scalar.return_value = None
    mock_result_avail_max = AsyncMock()
    mock_result_avail_max.scalar.return_value = None
    mock_result_breakdown = AsyncMock()
    mock_result_breakdown.return_value = []

    mock_session.execute.side_effect = [
        mock_result_total,
        mock_result_present,
        mock_result_gap,
        mock_result_min,
        mock_result_max,
        mock_result_avail_min,
        mock_result_avail_max,
        mock_result_breakdown,
    ]

    result = await get_ticker_coverage(mock_session, "AAPL")
    assert "available_at_min" in result
    assert "available_at_max" in result
    assert "gap_breakdown" in result


@pytest.mark.asyncio
async def test_get_ticker_coverage_structure() -> None:
    """Verify get_ticker_coverage returns expected keys."""
    mock_session = AsyncMock()
    mock_session.execute = AsyncMock()

    mock_result = AsyncMock()
    mock_result.scalar.return_value = 5
    mock_result_none = AsyncMock()
    mock_result_none.scalar.return_value = None
    mock_result_breakdown = AsyncMock()
    mock_result_breakdown.return_value = []

    mock_session.execute.side_effect = [
        mock_result,
        mock_result,
        mock_result,
        mock_result_none,
        mock_result_none,
        mock_result_none,
        mock_result_none,
        mock_result_breakdown,
    ]

    result = await get_ticker_coverage(mock_session, "MSFT")
    expected_keys = {
        "total_days", "present_days", "gap_count", "gap_breakdown",
        "first_date", "last_date", "available_at_min", "available_at_max",
    }
    assert set(result.keys()) == expected_keys
