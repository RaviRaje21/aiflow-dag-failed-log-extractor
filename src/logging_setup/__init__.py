"""Logging setup package for the incident resolution agent."""

from src.logging_setup.setup import configure_logging
from src.logging_setup.setup import get_logger

__all__ = ["configure_logging", "get_logger"]
