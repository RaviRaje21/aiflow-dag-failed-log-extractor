"""Read and search functions for the SQLite knowledge base."""

import sqlite3

from src.knowledge_base.connection import get_database_path
from src.knowledge_base.connection import open_database
from src.logging_setup import get_logger

logger = get_logger("knowledge_base.queries")


def row_to_dict(row: sqlite3.Row) -> dict:
    """Convert a sqlite3.Row object into a plain dictionary."""
    return {key: row[key] for key in row.keys()}


def rows_to_dicts(rows: list) -> list:
    """Convert a list of sqlite3.Row objects into plain dictionaries."""
    return [row_to_dict(row) for row in rows]


def search_knowledge_articles(connection: sqlite3.Connection, query_text: str, limit: int) -> list:
    """Search knowledge articles by title, content, tags, or category."""
    search_sql = """
        SELECT id, title, category, content, tags, created_at
        FROM knowledge_articles
        WHERE title LIKE ?
           OR content LIKE ?
           OR tags LIKE ?
           OR category LIKE ?
        ORDER BY id
        LIMIT ?;
    """
    pattern = f"%{query_text}%"
    rows = connection.execute(
        search_sql,
        (pattern, pattern, pattern, pattern, limit),
    ).fetchall()
    return rows_to_dicts(rows)


def search_incident_patterns(connection: sqlite3.Connection, query_text: str, limit: int) -> list:
    """Search incident patterns by signature, category, or root cause."""
    search_sql = """
        SELECT id, pattern_name, category, error_signature,
               typical_root_cause, severity
        FROM incident_patterns
        WHERE pattern_name LIKE ?
           OR category LIKE ?
           OR error_signature LIKE ?
           OR typical_root_cause LIKE ?
        ORDER BY
            CASE severity
                WHEN 'high' THEN 1
                WHEN 'medium' THEN 2
                ELSE 3
            END,
            id
        LIMIT ?;
    """
    pattern = f"%{query_text}%"
    rows = connection.execute(
        search_sql,
        (pattern, pattern, pattern, pattern, limit),
    ).fetchall()
    return rows_to_dicts(rows)


def search_resolution_examples(connection: sqlite3.Connection, query_text: str, limit: int) -> list:
    """Search resolution examples by title or resolution text."""
    search_sql = """
        SELECT
            resolution_examples.id,
            resolution_examples.incident_pattern_id,
            incident_patterns.pattern_name,
            incident_patterns.category,
            resolution_examples.title,
            resolution_examples.resolution_steps,
            resolution_examples.validation_steps,
            resolution_examples.escalation_hint
        FROM resolution_examples
        JOIN incident_patterns
          ON incident_patterns.id = resolution_examples.incident_pattern_id
        WHERE resolution_examples.title LIKE ?
           OR resolution_examples.resolution_steps LIKE ?
           OR resolution_examples.validation_steps LIKE ?
           OR incident_patterns.pattern_name LIKE ?
        ORDER BY resolution_examples.id
        LIMIT ?;
    """
    pattern = f"%{query_text}%"
    rows = connection.execute(
        search_sql,
        (pattern, pattern, pattern, pattern, limit),
    ).fetchall()
    return rows_to_dicts(rows)


def search_knowledge_base(settings: dict, query_text: str, limit: int = 5) -> dict:
    """
    Search all knowledge base tables for a text query.

    Args:
        settings: Application settings from load_settings().
        query_text: Free-text query (for example, part of an error message).
        limit: Maximum rows to return per table.

    Returns:
        Search results grouped by table name.
    """
    normalized_query = query_text.strip()
    if not normalized_query:
        raise ValueError("Search query cannot be empty.")

    db_path = get_database_path(settings)
    connection = open_database(db_path)
    try:
        results = {
            "query": normalized_query,
            "database_path": db_path,
            "knowledge_articles": search_knowledge_articles(
                connection, normalized_query, limit
            ),
            "incident_patterns": search_incident_patterns(
                connection, normalized_query, limit
            ),
            "resolution_examples": search_resolution_examples(
                connection, normalized_query, limit
            ),
        }
    finally:
        connection.close()

    total_matches = (
        len(results["knowledge_articles"])
        + len(results["incident_patterns"])
        + len(results["resolution_examples"])
    )
    results["total_matches"] = total_matches

    logger.info(
        "Knowledge base search completed. query=%s total_matches=%d",
        normalized_query,
        total_matches,
    )
    return results


def get_knowledge_base_stats(settings: dict) -> dict:
    """Return database path and table counts."""
    from src.knowledge_base.loader import get_table_counts

    db_path = get_database_path(settings)
    connection = open_database(db_path)
    try:
        counts = get_table_counts(connection)
    finally:
        connection.close()

    return {
        "database_path": db_path,
        "table_counts": counts,
        "status": "ok",
    }
