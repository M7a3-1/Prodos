"""Logging setup, shared by the whole engine."""

import logging
import sys


def setup_logging(level: str = "WARNING") -> None:
    """Send log messages to stderr, so they never mix with the events printed on stdout."""
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.WARNING),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        stream=sys.stderr,
        force=True,
    )
