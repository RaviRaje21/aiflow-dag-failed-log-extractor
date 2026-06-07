"""Helper functions for RAG retrieval configuration."""

from src.rag.vector_store.pipeline import get_vector_store_stats


def should_use_api_embeddings_for_rag(settings: dict, use_api_flag: bool = False) -> bool:
    """
    Decide whether retrieval should use API query embeddings.

    Uses the explicit CLI flag when provided, otherwise matches the
    embedding mode stored in the vector database.
    """
    if use_api_flag:
        return True

    try:
        stats = get_vector_store_stats(settings)
    except Exception:
        return False

    return stats.get("embedding_mode") == "api"
