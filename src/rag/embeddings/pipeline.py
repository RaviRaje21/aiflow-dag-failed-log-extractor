"""Main embedding pipeline for Phase 3 RAG."""

from src.logging_setup import get_logger
from src.rag.chunking.storage import load_document_chunks
from src.rag.embeddings.api_embedder import embed_text_batch_with_api
from src.rag.embeddings.dry_run_embedder import build_dry_run_embedding
from src.rag.embeddings.record_builder import build_embedding_record
from src.rag.embeddings.storage import get_embeddings_file_path
from src.rag.embeddings.storage import save_document_embeddings

logger = get_logger("rag.embeddings.pipeline")


def chunk_list_into_batches(items: list, batch_size: int) -> list:
    """Split a list into fixed-size batches."""
    if batch_size <= 0:
        raise ValueError("batch_size must be greater than 0.")

    batches = []
    for start_index in range(0, len(items), batch_size):
        batches.append(items[start_index : start_index + batch_size])
    return batches


def embed_chunks_with_dry_run(chunks: list, settings: dict) -> list:
    """Create deterministic pseudo-embeddings for all chunks."""
    dimensions = settings["rag"]["dry_run_embedding_dimensions"]
    model_name = "dry-run-hash-embedding"
    records = []

    for chunk in chunks:
        embedding_vector = build_dry_run_embedding(
            text=chunk["text"],
            dimensions=dimensions,
        )
        records.append(
            build_embedding_record(
                chunk=chunk,
                embedding_vector=embedding_vector,
                embedding_mode="dry_run",
                embedding_model=model_name,
            )
        )

    return records


def embed_chunks_with_api(chunks: list, settings: dict) -> list:
    """Create API embeddings for all chunks in batches."""
    batch_size = settings["rag"]["embedding_batch_size"]
    model_name = settings["rag"]["embedding_model"]
    records = []

    chunk_batches = chunk_list_into_batches(chunks, batch_size)
    for chunk_batch in chunk_batches:
        texts = [chunk["text"] for chunk in chunk_batch]
        vectors = embed_text_batch_with_api(texts=texts, settings=settings)

        for chunk, embedding_vector in zip(chunk_batch, vectors):
            records.append(
                build_embedding_record(
                    chunk=chunk,
                    embedding_vector=embedding_vector,
                    embedding_mode="api",
                    embedding_model=model_name,
                )
            )

    return records


def embed_all_chunks(settings: dict, use_api: bool = False) -> dict:
    """
    Load saved chunks and generate embeddings for each one.

    Args:
        settings: Application settings from load_settings().
        use_api: When True, call Google GenAI embeddings (API key required).

    Returns:
        Embedding result dictionary including all records.
    """
    chunk_result = load_document_chunks(settings)
    chunks = chunk_result.get("chunks", [])
    if not chunks:
        raise ValueError(
            "No chunks found to embed. Run --chunk-documents first."
        )

    if use_api:
        records = embed_chunks_with_api(chunks=chunks, settings=settings)
        embedding_mode = "api"
        embedding_model = settings["rag"]["embedding_model"]
    else:
        records = embed_chunks_with_dry_run(chunks=chunks, settings=settings)
        embedding_mode = "dry_run"
        embedding_model = "dry-run-hash-embedding"

    embedding_result = {
        "phase": "step_16_embeddings",
        "embedding_mode": embedding_mode,
        "embedding_model": embedding_model,
        "embedded_count": len(records),
        "chunk_count": len(chunks),
        "chunks_file_path": chunk_result.get("chunks_file_path"),
        "embeddings_file_path": get_embeddings_file_path(settings),
        "records": records,
        "status": "completed",
    }

    save_summary = save_document_embeddings(settings, embedding_result)
    embedding_result["save_summary"] = save_summary

    logger.info(
        "Embedding pipeline completed. mode=%s embedded_count=%d",
        embedding_mode,
        len(records),
    )

    return embedding_result
