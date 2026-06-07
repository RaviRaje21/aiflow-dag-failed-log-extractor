"""Load source documents that will be chunked for RAG."""

from pathlib import Path

from src.knowledge_base.connection import get_database_path
from src.knowledge_base.connection import open_database
from src.knowledge_base.queries import row_to_dict
from src.logging_setup import get_logger
from src.mappings.reader import read_dag_runbook_mapping
from src.runbooks.runbook_reader import load_runbook_markdown
from src.runbooks.runbook_reader import parse_runbook_sections

logger = get_logger("rag.chunking.loaders")


def build_runbook_metadata(mapping_row: dict) -> dict:
    """Build metadata attached to runbook chunks."""
    return {
        "dag_id": mapping_row["dag_id"],
        "runbook_file": mapping_row["runbook_file"],
        "owner_team": mapping_row["owner_team"],
        "priority": mapping_row["priority"],
    }


def load_runbook_documents(settings: dict) -> list:
    """
    Load runbook Markdown files as section-level documents.

    Each level-2 heading (##) becomes one document before size splitting.
    """
    mapping_file = settings["paths"]["dag_runbook_mapping_file"]
    runbooks_dir = settings["paths"]["runbooks_dir"]
    mapping_rows = read_dag_runbook_mapping(mapping_file)

    documents = []
    for mapping_row in mapping_rows:
        runbook_path = str(Path(runbooks_dir) / mapping_row["runbook_file"])
        markdown_text = load_runbook_markdown(runbook_path)
        sections = parse_runbook_sections(markdown_text)
        metadata = build_runbook_metadata(mapping_row)

        for section_title, section_text in sections.items():
            if not section_text.strip():
                continue

            documents.append(
                {
                    "document_id": mapping_row["dag_id"],
                    "source_type": "runbook",
                    "source_path": runbook_path,
                    "section_title": section_title,
                    "text": section_text.strip(),
                    "metadata": dict(metadata),
                }
            )

    logger.info("Loaded runbook documents for chunking. count=%d", len(documents))
    return documents


def load_dag_documents(settings: dict) -> list:
    """Load Airflow DAG Python files as documents."""
    dags_dir = Path(settings["paths"]["dags_dir"])
    if not dags_dir.is_dir():
        raise FileNotFoundError(f"DAG directory not found: {dags_dir}")

    documents = []
    for dag_file in sorted(dags_dir.glob("*.py")):
        source_text = dag_file.read_text(encoding="utf-8").strip()
        if not source_text:
            continue

        documents.append(
            {
                "document_id": dag_file.stem,
                "source_type": "dag",
                "source_path": str(dag_file.resolve()),
                "section_title": "full_source",
                "text": source_text,
                "metadata": {
                    "dag_id": dag_file.stem,
                    "file_name": dag_file.name,
                },
            }
        )

    logger.info("Loaded DAG documents for chunking. count=%d", len(documents))
    return documents


def load_knowledge_base_documents(settings: dict) -> list:
    """Load knowledge base articles from SQLite as documents."""
    db_path = get_database_path(settings)
    connection = open_database(db_path)
    documents = []

    try:
        rows = connection.execute(
            """
            SELECT id, title, category, content, tags
            FROM knowledge_articles
            ORDER BY id;
            """
        ).fetchall()

        for row in rows:
            article = row_to_dict(row)
            content = article.get("content", "").strip()
            if not content:
                continue

            documents.append(
                {
                    "document_id": f"kb_article_{article['id']}",
                    "source_type": "knowledge_base",
                    "source_path": db_path,
                    "section_title": article["title"],
                    "text": content,
                    "metadata": {
                        "article_id": article["id"],
                        "title": article["title"],
                        "category": article["category"],
                        "tags": article["tags"],
                    },
                }
            )
    finally:
        connection.close()

    logger.info(
        "Loaded knowledge base documents for chunking. count=%d",
        len(documents),
    )
    return documents


def load_documents_by_source_type(settings: dict, source_type: str) -> list:
    """
    Load documents for one source type.

    Supported values: runbook, dag, knowledge_base, all.
    """
    if source_type == "runbook":
        return load_runbook_documents(settings)

    if source_type == "dag":
        return load_dag_documents(settings)

    if source_type == "knowledge_base":
        return load_knowledge_base_documents(settings)

    if source_type == "all":
        return (
            load_runbook_documents(settings)
            + load_dag_documents(settings)
            + load_knowledge_base_documents(settings)
        )

    raise ValueError(
        f"Unsupported source_type '{source_type}'. "
        "Use runbook, dag, knowledge_base, or all."
    )
