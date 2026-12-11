"""Structured logging setup for the backend."""

import logging
import sys


def configure_logging(debug: bool = False) -> None:
    """Configure root application logging."""
    level = logging.DEBUG if debug else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        handlers=[logging.StreamHandler(sys.stdout)],
        force=True,
    )

