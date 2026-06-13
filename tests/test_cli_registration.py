"""Regression tests for CLI-side agent registration.

These tests run in a fresh subprocess so that module-level registration
side-effects are not masked by prior imports in the test process.
"""

import subprocess
import sys


def test_cli_entry_point_registers_technical_analyst():
    """Importing the CLI entry point should register the technical analyst."""
    code = (
        "import fin_prediction.__main__\n"
        "from fin_prediction.orchestration.registry import get_registered_agents\n"
        "assert 'technical_analyst' in get_registered_agents(), 'technical_analyst not registered'\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr


def test_cli_app_import_registers_technical_analyst():
    """Importing the CLI app module should also register the technical analyst."""
    code = (
        "import fin_prediction.cli.app\n"
        "from fin_prediction.orchestration.registry import get_registered_agents\n"
        "assert 'technical_analyst' in get_registered_agents(), 'technical_analyst not registered'\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
