"""Database connection helpers for the SQLite knowledge base."""

import sqlite3
from pathlib import Path


def get_database_path(settings: dict) -> str:
    """Return the configured SQLite database file path."""
    return settings["paths"]["knowledge_base_db_file"]


def ensure_parent_directory(db_path: str) -> None:
    """Create parent folders for the SQLite file if they do not exist."""
    parent_dir = Path(db_path).parent
    parent_dir.mkdir(parents=True, exist_ok=True)


def open_database(db_path: str) -> sqlite3.Connection:
    """
    Open a SQLite connection with row dictionaries enabled.

    row_factory makes query results easier to read as dict-like rows.
    """
    ensure_parent_directory(db_path)
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON;")
    return connection
