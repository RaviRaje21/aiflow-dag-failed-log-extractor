"""Timing helpers for workflow monitoring."""

import time
from datetime import datetime
from datetime import timezone


def utc_timestamp() -> str:
    """Return the current UTC time as an ISO-8601 string."""
    return datetime.now(timezone.utc).isoformat()


def start_perf_timer() -> float:
    """Start a high-resolution performance timer."""
    return time.perf_counter()


def elapsed_milliseconds(start_perf: float) -> float:
    """Calculate elapsed milliseconds from a perf_counter start value."""
    elapsed_seconds = time.perf_counter() - start_perf
    return round(elapsed_seconds * 1000, 2)
