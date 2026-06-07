"""Functions to create and seed the local SQLite knowledge base."""

import sqlite3
from pathlib import Path

from src.knowledge_base.connection import get_database_path
from src.knowledge_base.connection import open_database
from src.knowledge_base.sample_data import SAMPLE_INCIDENT_PATTERNS
from src.knowledge_base.sample_data import SAMPLE_KNOWLEDGE_ARTICLES
from src.knowledge_base.sample_data import SAMPLE_RESOLUTION_EXAMPLES
from src.knowledge_base.schema import SCHEMA_STATEMENTS
from src.logging_setup import get_logger

logger = get_logger("knowledge_base.loader")


def knowledge_base_exists(db_path: str) -> bool:
    """Return True when the SQLite database file already exists."""
    return Path(db_path).is_file()


def create_schema(connection: sqlite3.Connection) -> None:
    """Create all knowledge base tables if they do not exist."""
    for statement in SCHEMA_STATEMENTS:
        connection.execute(statement)
    connection.commit()
    logger.info("Knowledge base schema created or verified.")


def clear_tables(connection: sqlite3.Connection) -> None:
    """Delete all rows from knowledge base tables."""
    connection.execute("DELETE FROM resolution_examples;")
    connection.execute("DELETE FROM incident_patterns;")
    connection.execute("DELETE FROM knowledge_articles;")
    connection.commit()
    logger.info("Knowledge base tables cleared.")


def insert_knowledge_articles(connection: sqlite3.Connection) -> int:
    """Insert sample knowledge articles and return inserted row count."""
    insert_sql = """
        INSERT INTO knowledge_articles (title, category, content, tags)
        VALUES (?, ?, ?, ?);
    """
    inserted_count = 0
    for article in SAMPLE_KNOWLEDGE_ARTICLES:
        connection.execute(
            insert_sql,
            (
                article["title"],
                article["category"],
                article["content"],
                article["tags"],
            ),
        )
        inserted_count += 1
    return inserted_count


def insert_incident_patterns(connection: sqlite3.Connection) -> dict:
    """
    Insert sample incident patterns.

    Returns:
        Mapping of pattern_name to database id.
    """
    insert_sql = """
        INSERT INTO incident_patterns (
            pattern_name, category, error_signature,
            typical_root_cause, severity
        )
        VALUES (?, ?, ?, ?, ?);
    """
    pattern_id_map = {}
    for pattern in SAMPLE_INCIDENT_PATTERNS:
        cursor = connection.execute(
            insert_sql,
            (
                pattern["pattern_name"],
                pattern["category"],
                pattern["error_signature"],
                pattern["typical_root_cause"],
                pattern["severity"],
            ),
        )
        pattern_id_map[pattern["pattern_name"]] = cursor.lastrowid
    return pattern_id_map


def insert_resolution_examples(
    connection: sqlite3.Connection,
    pattern_id_map: dict,
) -> int:
    """Insert sample resolution examples linked to incident patterns."""
    insert_sql = """
        INSERT INTO resolution_examples (
            incident_pattern_id, title, resolution_steps,
            validation_steps, escalation_hint
        )
        VALUES (?, ?, ?, ?, ?);
    """
    inserted_count = 0
    for example in SAMPLE_RESOLUTION_EXAMPLES:
        pattern_id = pattern_id_map[example["pattern_name"]]
        connection.execute(
            insert_sql,
            (
                pattern_id,
                example["title"],
                example["resolution_steps"],
                example["validation_steps"],
                example["escalation_hint"],
            ),
        )
        inserted_count += 1
    return inserted_count


def seed_sample_data(connection: sqlite3.Connection) -> dict:
    """Insert all sample records into the knowledge base."""
    article_count = insert_knowledge_articles(connection)
    pattern_id_map = insert_incident_patterns(connection)
    resolution_count = insert_resolution_examples(connection, pattern_id_map)
    connection.commit()

    counts = {
        "knowledge_articles": article_count,
        "incident_patterns": len(pattern_id_map),
        "resolution_examples": resolution_count,
    }
    logger.info("Sample knowledge base data seeded. counts=%s", counts)
    return counts


def get_table_counts(connection: sqlite3.Connection) -> dict:
    """Return row counts for each knowledge base table."""
    tables = ["knowledge_articles", "incident_patterns", "resolution_examples"]
    counts = {}
    for table_name in tables:
        query = f"SELECT COUNT(*) AS row_count FROM {table_name};"
        row = connection.execute(query).fetchone()
        counts[table_name] = row["row_count"]
    return counts


def initialize_knowledge_base(settings: dict, force_reseed: bool = False) -> dict:
    """
    Create and seed the SQLite knowledge base.

    Args:
        settings: Application settings from load_settings().
        force_reseed: When True, clears and re-inserts sample data.

    Returns:
        Summary dictionary with database path and table counts.
    """
    db_path = get_database_path(settings)
    db_exists = knowledge_base_exists(db_path)

    connection = open_database(db_path)
    try:
        create_schema(connection)

        if force_reseed or get_table_counts(connection)["knowledge_articles"] == 0:
            if force_reseed:
                clear_tables(connection)
            seed_counts = seed_sample_data(connection)
        else:
            seed_counts = {"message": "Database already seeded. Use force_reseed=True to reload."}

        table_counts = get_table_counts(connection)
    finally:
        connection.close()

    summary = {
        "database_path": db_path,
        "database_existed_before_init": db_exists,
        "force_reseed": force_reseed,
        "seed_result": seed_counts,
        "table_counts": table_counts,
        "status": "initialized",
    }
    logger.info(
        "Knowledge base initialized. path=%s counts=%s",
        db_path,
        table_counts,
    )
    return summary
