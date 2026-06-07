"""Schema definitions for the local SQLite vector store."""

VECTOR_RECORDS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS vector_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chunk_id TEXT NOT NULL UNIQUE,
    document_id TEXT NOT NULL,
    source_type TEXT NOT NULL,
    section_title TEXT,
    text_preview TEXT,
    char_count INTEGER,
    embedding_mode TEXT,
    embedding_model TEXT,
    embedding_dimensions INTEGER NOT NULL,
    embedding_json TEXT NOT NULL,
    metadata_json TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
"""

VECTOR_RECORDS_INDEX_SQL = """
CREATE INDEX IF NOT EXISTS idx_vector_records_source_type
ON vector_records (source_type);
"""

VECTOR_RECORDS_DOCUMENT_INDEX_SQL = """
CREATE INDEX IF NOT EXISTS idx_vector_records_document_id
ON vector_records (document_id);
"""

SCHEMA_STATEMENTS = [
    VECTOR_RECORDS_TABLE_SQL,
    VECTOR_RECORDS_INDEX_SQL,
    VECTOR_RECORDS_DOCUMENT_INDEX_SQL,
]
