"""Local SQLite vector store package for the RAG pipeline."""

from src.rag.vector_store.pipeline import build_vector_store
from src.rag.vector_store.pipeline import get_vector_store_stats
from src.rag.vector_store.pipeline import search_vector_store

__all__ = [
    "build_vector_store",
    "get_vector_store_stats",
    "search_vector_store",
]
