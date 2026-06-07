"""RAG package for document chunking, embeddings, and retrieval."""

from src.rag.chunking.pipeline import chunk_all_documents
from src.rag.chunking.storage import get_document_chunk_stats
from src.rag.chunking.storage import load_document_chunks
from src.rag.embeddings.pipeline import embed_all_chunks
from src.rag.embeddings.storage import get_document_embedding_stats
from src.rag.embeddings.storage import load_document_embeddings
from src.rag.retrieval.pipeline import retrieve_context
from src.rag.vector_store.pipeline import build_vector_store
from src.rag.vector_store.pipeline import get_vector_store_stats
from src.rag.vector_store.pipeline import search_vector_store

__all__ = [
    "build_vector_store",
    "chunk_all_documents",
    "embed_all_chunks",
    "get_document_chunk_stats",
    "get_document_embedding_stats",
    "get_vector_store_stats",
    "load_document_chunks",
    "load_document_embeddings",
    "retrieve_context",
    "search_vector_store",
]
