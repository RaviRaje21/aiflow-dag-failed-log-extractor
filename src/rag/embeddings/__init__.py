"""Embedding generation package for the RAG pipeline."""

from src.rag.embeddings.pipeline import embed_all_chunks
from src.rag.embeddings.storage import get_document_embedding_stats
from src.rag.embeddings.storage import load_document_embeddings

__all__ = [
    "embed_all_chunks",
    "get_document_embedding_stats",
    "load_document_embeddings",
]
