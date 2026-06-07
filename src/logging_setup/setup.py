"""Functions to configure Python logging for the incident agent."""

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from src.logging_setup.formatters import build_log_date_format
from src.logging_setup.formatters import build_log_format

LOG_LEVEL_MAP = {
    "DEBUG": logging.DEBUG,
    "INFO": logging.INFO,
    "WARNING": logging.WARNING,
    "ERROR": logging.ERROR,
    "CRITICAL": logging.CRITICAL,
}


def parse_log_level(level_name: str) -> int:
    """
    Convert a log level name (for example, INFO) to a logging module constant.

    Args:
        level_name: Uppercase level name from settings.

    Returns:
        Numeric logging level used by the logging module.
    """
    normalized = level_name.upper()
    if normalized not in LOG_LEVEL_MAP:
        allowed_values = ", ".join(sorted(LOG_LEVEL_MAP.keys()))
        raise ValueError(
            f"Invalid LOG_LEVEL '{level_name}'. Allowed values: {allowed_values}"
        )
    return LOG_LEVEL_MAP[normalized]


def build_formatter() -> logging.Formatter:
    """Create one shared formatter for console and file handlers."""
    return logging.Formatter(
        fmt=build_log_format(),
        datefmt=build_log_date_format(),
    )


def build_console_handler(log_level: int, formatter: logging.Formatter) -> logging.Handler:
    """
    Create a console handler that writes logs to stderr.

    stderr is used so JSON output on stdout stays clean in CLI mode.
    """
    console_handler = logging.StreamHandler(sys.stderr)
    console_handler.setLevel(log_level)
    console_handler.setFormatter(formatter)
    return console_handler


def build_file_handler(
    log_file_path: Path,
    log_level: int,
    formatter: logging.Formatter,
    max_bytes: int,
    backup_count: int,
) -> logging.Handler:
    """
    Create a rotating file handler for persistent logs.

    Rotating logs prevent one large file from growing forever.
    """
    log_file_path.parent.mkdir(parents=True, exist_ok=True)

    file_handler = RotatingFileHandler(
        filename=log_file_path,
        maxBytes=max_bytes,
        backupCount=backup_count,
        encoding="utf-8",
    )
    file_handler.setLevel(log_level)
    file_handler.setFormatter(formatter)
    return file_handler


def configure_logging(settings: dict) -> None:
    """
    Configure application-wide logging based on settings.

    This should be called once near application startup, after load_settings().
    """
    log_level = parse_log_level(settings["log_level"])
    formatter = build_formatter()

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.setLevel(log_level)

    root_logger.addHandler(build_console_handler(log_level, formatter))

    logging_config = settings["logging"]
    if logging_config["log_to_file"]:
        log_file_path = Path(logging_config["log_file_path"])
        file_handler = build_file_handler(
            log_file_path=log_file_path,
            log_level=log_level,
            formatter=formatter,
            max_bytes=logging_config["log_max_bytes"],
            backup_count=logging_config["log_backup_count"],
        )
        root_logger.addHandler(file_handler)

    # Keep external library noise lower than our app logs.
    logging.getLogger("google").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)


def get_logger(module_name: str) -> logging.Logger:
    """
    Return a named logger for a module.

    Args:
        module_name: Short module label (for example, orchestrator or config).

    Returns:
        Standard library Logger instance.
    """
    return logging.getLogger(module_name)
