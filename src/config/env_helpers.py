"""Low-level helpers for reading environment variables."""

import os


def get_env_string(name: str, default: str = "") -> str:
    """
    Read a string environment variable.

    Args:
        name: Environment variable name (for example, APP_ENV).
        default: Value to return when the variable is missing or empty.

    Returns:
        The trimmed environment variable value, or the default.
    """
    raw_value = os.getenv(name)
    if raw_value is None:
        return default

    trimmed_value = raw_value.strip()
    if not trimmed_value:
        return default

    return trimmed_value


def parse_bool_text(value: str) -> bool:
    """
    Convert common true/false text values to a boolean.

    Accepted true values: true, 1, yes, on
    Accepted false values: false, 0, no, off
    """
    normalized = value.strip().lower()

    if normalized in {"true", "1", "yes", "on"}:
        return True

    if normalized in {"false", "0", "no", "off"}:
        return False

    raise ValueError(
        f"Invalid boolean value '{value}'. "
        "Use true/false, yes/no, on/off, or 1/0."
    )


def get_env_bool(name: str, default: bool = False) -> bool:
    """
    Read a boolean environment variable.

    If the variable is missing, return the default.
    If present, parse it with parse_bool_text.
    """
    raw_value = os.getenv(name)
    if raw_value is None:
        return default

    trimmed_value = raw_value.strip()
    if not trimmed_value:
        return default

    return parse_bool_text(trimmed_value)
