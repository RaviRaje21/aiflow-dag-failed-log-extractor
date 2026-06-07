"""Knowledge base package for local SQLite storage and retrieval."""

from src.knowledge_base.loader import initialize_knowledge_base
from src.knowledge_base.queries import get_knowledge_base_stats
from src.knowledge_base.queries import search_knowledge_base

__all__ = [
    "initialize_knowledge_base",
    "get_knowledge_base_stats",
    "search_knowledge_base",
]
