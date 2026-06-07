"""Save and load embedding records for the RAG pipeline."""

import json
from collections import Counter
from pathlib import Path

from src.logging_setup import get_logger

logger = get_logger("rag.embeddings.storage")


def get_embeddings_file_path(settings: dict) -> str:
    """Return the JSON file path used to store chunk embeddings."""
    return settings["rag"]["document_embeddings_file"]


def ensure_embeddings_directory(embeddings_file_path: str) -> None:
    """Create the embeddings output directory if needed."""
    embeddings_path = Path(embeddings_file_path)
    embeddings_path.parent.mkdir(parents=True, exist_ok=True)


def save_document_embeddings(settings: dict, embedding_result: dict) -> dict:
    """Save embedding records to a JSON file."""
    embeddings_file_path = get_embeddings_file_path(settings)
    ensure_embeddings_directory(embeddings_file_path)

    with Path(embeddings_file_path).open("w", encoding="utf-8") as output_file:
        json.dump(embedding_result, output_file, indent=2)

    logger.info(
        "Saved document embeddings. path=%s count=%d",
        embeddings_file_path,
        embedding_result.get("embedded_count", 0),
    )

    return {
        "embeddings_file_path": embeddings_file_path,
        "embedded_count": embedding_result.get("embedded_count", 0),
        "status": "saved",
    }


def load_document_embeddings(settings: dict) -> dict:
    """
    Load previously saved embedding records.

    Raises:
        FileNotFoundError: If embeddings file does not exist.
    """
    embeddings_file_path = get_embeddings_file_path(settings)
    embeddings_path = Path(embeddings_file_path)

    if not embeddings_path.is_file():
        raise FileNotFoundError(
            f"Embeddings file not found: {embeddings_file_path}. "
            "Run --embed-documents first."
        )

    with embeddings_path.open("r", encoding="utf-8") as input_file:
        embedding_result = json.load(input_file)

    logger.info(
        "Loaded document embeddings. path=%s count=%d",
        embeddings_file_path,
        embedding_result.get("embedded_count", 0),
    )
    return embedding_result


def get_document_embedding_stats(embedding_result: dict) -> dict:
    """Return summary statistics for saved embeddings."""
    records = embedding_result.get("records", [])
    source_counts = Counter(record["source_type"] for record in records)
    document_counts = Counter(record["document_id"] for record in records)
    dimensions = [record["embedding_dimensions"] for record in records]

    return {
        "embedded_count": len(records),
        "embedding_mode": embedding_result.get("embedding_mode"),
        "embedding_model": embedding_result.get("embedding_model"),
        "source_type_counts": dict(source_counts),
        "document_counts": dict(document_counts),
        "embedding_dimensions": dimensions[0] if dimensions else 0,
        "chunks_file_path": embedding_result.get("chunks_file_path"),
        "embeddings_file_path": embedding_result.get("embeddings_file_path"),
        "status": "ok",
    }
