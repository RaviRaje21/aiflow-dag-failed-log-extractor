"""Log message format helpers."""


def build_log_format() -> str:
    """
    Build the text format used by all log handlers.

    Example output line:
        2026-06-06 10:15:30 | INFO     | orchestrator | Incident validated
    """
    return "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"


def build_log_date_format() -> str:
    """Build the timestamp format for log lines."""
    return "%Y-%m-%d %H:%M:%S"
