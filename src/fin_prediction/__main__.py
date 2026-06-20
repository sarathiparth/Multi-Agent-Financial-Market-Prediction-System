"""Entry point for fin-prediction CLI.

Usage: python -m fin_prediction [command] [options]
       fin-prediction [command] [options] (if installed via pip)
"""

from dotenv import load_dotenv

from fin_prediction.cli.app import app
from fin_prediction.log_config.config import configure_logging

# Import agents package to trigger agent registration side-effects
# (e.g. technical_analyst self-registers via register_agent()).
import fin_prediction.agents  # noqa: F401


def main() -> None:
    """Configure logging and run the CLI app."""
    load_dotenv()
    configure_logging()  # default: INFO level, JSON output
    app()


if __name__ == "__main__":
    main()
