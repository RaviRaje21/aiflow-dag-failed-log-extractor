"""Load embedding records into the local vector store."""

import json
import sqlite3

from src.logging_setup import get_logger
from src.rag.embeddings.storage import load_document_embeddings
from src.rag.vector_store.connection import get_vector_store_path
from src.rag.vector_store.connection import open_vector_store
from src.rag.vector_store.schema import SCHEMA_STATEMENTS

logger = get_logger("rag.vector_store.loader")


def create_schema(connection: sqlite3.Connection) -> None:
    """Create vector store tables and indexes if they do not exist."""
    for statement in SCHEMA_STATEMENTS:
        connection.execute(statement)
    connection.commit()
    logger.info("Vector store schema created or verified.")


def clear_vector_records(connection: sqlite3.Connection) -> None:
    """Delete all rows from the vector_records table."""
    connection.execute("DELETE FROM vector_records;")
    connection.commit()
    logger.info("Vector store records cleared.")


def row_to_dict(row: sqlite3.Row) -> dict:
    """Convert a sqlite3.Row object into a plain dictionary."""
    return {key: row[key] for key in row.keys()}


def insert_vector_record(connection: sqlite3.Connection, record: dict) -> None:
    """Insert one embedding record into the vector store."""
    insert_sql = """
        INSERT OR REPLACE INTO vector_records (
            chunk_id,
            document_id,
            source_type,
            section_title,
            text_preview,
            char_count,
            embedding_mode,
            embedding_model,
            embedding_dimensions,
            embedding_json,
            metadata_json
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
    """
    connection.execute(
        insert_sql,
        (
            record["chunk_id"],
            record["document_id"],
            record["source_type"],
            record.get("section_title", ""),
            record.get("text_preview", ""),
            record.get("char_count", 0),
            record.get("embedding_mode", ""),
            record.get("embedding_model", ""),
            record["embedding_dimensions"],
            json.dumps(record["embedding"]),
            json.dumps(record.get("metadata", {})),
        ),
    )


def load_vector_records_from_embeddings(settings: dict) -> list:
    """Load embedding records from the Step 16 JSON file."""
    embedding_result = load_document_embeddings(settings)
    return embedding_result.get("records", [])


def fetch_all_vector_records(connection: sqlite3.Connection) -> list:
    """Load all vector records from SQLite and decode JSON fields."""
    rows = connection.execute(
        """
        SELECT
            chunk_id,
            document_id,
            source_type,
            section_title,
            text_preview,
            char_count,
            embedding_mode,
            embedding_model,
            embedding_dimensions,
            embedding_json,
            metadata_json
        FROM vector_records
        ORDER BY id;
        """
    ).fetchall()

    records = []
    for row in rows:
        record = row_to_dict(row)
        record["embedding"] = json.loads(record.pop("embedding_json"))
        metadata_json = record.pop("metadata_json")
        record["metadata"] = json.loads(metadata_json) if metadata_json else {}
        records.append(record)

    return records


def fetch_vector_records_by_source_type(
    connection: sqlite3.Connection,
    source_type: str,
) -> list:
    """Load vector records filtered by source_type."""
    rows = connection.execute(
        """
        SELECT
            chunk_id,
            document_id,
            source_type,
            section_title,
            text_preview,
            char_count,
            embedding_mode,
            embedding_model,
            embedding_dimensions,
            embedding_json,
            metadata_json
        FROM vector_records
        WHERE source_type = ?
        ORDER BY id;
        """,
        (source_type,),
    ).fetchall()

    records = []
    for row in rows:
        record = row_to_dict(row)
        record["embedding"] = json.loads(record.pop("embedding_json"))
        metadata_json = record.pop("metadata_json")
        record["metadata"] = json.loads(metadata_json) if metadata_json else {}
        records.append(record)

    return records
