"""Save and load chunked documents for the RAG pipeline."""

import json
from collections import Counter
from pathlib import Path

from src.logging_setup import get_logger

logger = get_logger("rag.chunking.storage")


def get_chunks_file_path(settings: dict) -> str:
    """Return the JSON file path used to store document chunks."""
    return settings["rag"]["document_chunks_file"]


def ensure_chunks_directory(chunks_file_path: str) -> None:
    """Create the chunks output directory if needed."""
    chunks_path = Path(chunks_file_path)
    chunks_path.parent.mkdir(parents=True, exist_ok=True)


def save_document_chunks(settings: dict, chunk_result: dict) -> dict:
    """
    Save chunk records to a JSON file.

    Args:
        settings: Application settings.
        chunk_result: Result dictionary from chunk_all_documents().

    Returns:
        Save summary with file path and chunk count.
    """
    chunks_file_path = get_chunks_file_path(settings)
    ensure_chunks_directory(chunks_file_path)

    with Path(chunks_file_path).open("w", encoding="utf-8") as output_file:
        json.dump(chunk_result, output_file, indent=2)

    logger.info(
        "Saved document chunks. path=%s count=%d",
        chunks_file_path,
        chunk_result.get("chunk_count", 0),
    )

    return {
        "chunks_file_path": chunks_file_path,
        "chunk_count": chunk_result.get("chunk_count", 0),
        "status": "saved",
    }


def load_document_chunks(settings: dict) -> dict:
    """
    Load previously saved chunk records.

    Raises:
        FileNotFoundError: If chunk file does not exist.
    """
    chunks_file_path = get_chunks_file_path(settings)
    chunks_path = Path(chunks_file_path)

    if not chunks_path.is_file():
        raise FileNotFoundError(
            f"Chunk file not found: {chunks_file_path}. "
            "Run --chunk-documents first."
        )

    with chunks_path.open("r", encoding="utf-8") as input_file:
        chunk_result = json.load(input_file)

    logger.info(
        "Loaded document chunks. path=%s count=%d",
        chunks_file_path,
        chunk_result.get("chunk_count", 0),
    )
    return chunk_result


def get_document_chunk_stats(chunk_result: dict) -> dict:
    """Return summary statistics for chunked documents."""
    chunks = chunk_result.get("chunks", [])
    source_counts = Counter(chunk["source_type"] for chunk in chunks)
    document_counts = Counter(chunk["document_id"] for chunk in chunks)
    split_method_counts = Counter(chunk["split_method"] for chunk in chunks)

    char_counts = [chunk["char_count"] for chunk in chunks]
    average_char_count = 0
    if char_counts:
        average_char_count = round(sum(char_counts) / len(char_counts), 2)

    return {
        "chunk_count": len(chunks),
        "source_type_counts": dict(source_counts),
        "document_counts": dict(document_counts),
        "split_method_counts": dict(split_method_counts),
        "average_char_count": average_char_count,
        "min_char_count": min(char_counts) if char_counts else 0,
        "max_char_count": max(char_counts) if char_counts else 0,
        "chunk_size_config": chunk_result.get("chunk_size"),
        "chunk_overlap_config": chunk_result.get("chunk_overlap"),
        "source_type_filter": chunk_result.get("source_type"),
        "chunks_file_path": chunk_result.get("chunks_file_path"),
        "status": "ok",
    }
