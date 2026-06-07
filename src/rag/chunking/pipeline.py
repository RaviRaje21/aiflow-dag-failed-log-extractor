"""Main document chunking pipeline for Phase 3 RAG."""

from src.logging_setup import get_logger
from src.rag.chunking.chunk_builder import chunk_documents
from src.rag.chunking.document_loaders import load_documents_by_source_type
from src.rag.chunking.storage import get_chunks_file_path
from src.rag.chunking.storage import save_document_chunks

logger = get_logger("rag.chunking.pipeline")

ALLOWED_CHUNK_SOURCE_TYPES = {
    "all",
    "runbook",
    "dag",
    "knowledge_base",
}


def validate_source_type(source_type: str) -> str:
    """Validate and normalize the requested source type."""
    normalized_source_type = source_type.strip().lower()
    if normalized_source_type not in ALLOWED_CHUNK_SOURCE_TYPES:
        allowed_values = ", ".join(sorted(ALLOWED_CHUNK_SOURCE_TYPES))
        raise ValueError(
            f"Invalid source_type '{source_type}'. Allowed values: {allowed_values}"
        )
    return normalized_source_type


def chunk_all_documents(settings: dict, source_type: str = "all") -> dict:
    """
    Load, chunk, and save documents from learning assets.

    Args:
        settings: Application settings from load_settings().
        source_type: One of all, runbook, dag, knowledge_base.

    Returns:
        Chunking result dictionary including all chunk records.
    """
    normalized_source_type = validate_source_type(source_type)
    chunk_size = settings["rag"]["chunk_size"]
    chunk_overlap = settings["rag"]["chunk_overlap"]

    if chunk_overlap >= chunk_size:
        raise ValueError("RAG_CHUNK_OVERLAP must be smaller than RAG_CHUNK_SIZE.")

    documents = load_documents_by_source_type(settings, normalized_source_type)
    chunks = chunk_documents(
        documents=documents,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )

    chunk_result = {
        "phase": "step_15_document_chunking",
        "source_type": normalized_source_type,
        "document_count": len(documents),
        "chunk_count": len(chunks),
        "chunk_size": chunk_size,
        "chunk_overlap": chunk_overlap,
        "chunks_file_path": get_chunks_file_path(settings),
        "chunks": chunks,
        "status": "completed",
    }

    save_summary = save_document_chunks(settings, chunk_result)
    chunk_result["save_summary"] = save_summary

    logger.info(
        "Document chunking completed. source_type=%s documents=%d chunks=%d",
        normalized_source_type,
        len(documents),
        len(chunks),
    )

    return chunk_result
