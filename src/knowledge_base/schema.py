"""SQL schema for the local SQLite knowledge base."""

KNOWLEDGE_ARTICLES_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS knowledge_articles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    content TEXT NOT NULL,
    tags TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""

INCIDENT_PATTERNS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS incident_patterns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pattern_name TEXT NOT NULL UNIQUE,
    category TEXT NOT NULL,
    error_signature TEXT NOT NULL,
    typical_root_cause TEXT NOT NULL,
    severity TEXT NOT NULL
);
"""

RESOLUTION_EXAMPLES_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS resolution_examples (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    incident_pattern_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    resolution_steps TEXT NOT NULL,
    validation_steps TEXT NOT NULL,
    escalation_hint TEXT NOT NULL,
    FOREIGN KEY (incident_pattern_id) REFERENCES incident_patterns (id)
);
"""

SCHEMA_STATEMENTS = [
    KNOWLEDGE_ARTICLES_TABLE_SQL,
    INCIDENT_PATTERNS_TABLE_SQL,
    RESOLUTION_EXAMPLES_TABLE_SQL,
]
