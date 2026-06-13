"""Entry point for fin-prediction CLI.

Usage: python -m fin_prediction [command] [options]
       fin-prediction [command] [options] (if installed via pip)
"""

from fin_prediction.cli.app import app
from fin_prediction.logging.config import configure_logging


def main() -> None:
    """Configure logging and run the CLI app."""
    configure_logging()  # default: INFO level, JSON output
    app()


if __name__ == "__main__":
    main()
