"""ADK tool function for searching the SQLite knowledge base."""

from src.config.settings import load_settings
from src.knowledge_base.queries import search_knowledge_base
from src.logging_setup import get_logger

logger = get_logger("agents.knowledge_base.tool")


def search_knowledge(query_text: str, limit: int = 5) -> dict:
    """
    Search the internal knowledge base for similar incidents and fixes.

    This function is registered as an ADK tool. The LLM agent calls it with
    query_text (usually part of an error message) to find incident patterns,
    knowledge articles, and resolution examples.

    Args:
        query_text: Free-text search query (for example, 403 Access Denied).
        limit: Maximum rows to return per table (default: 5).

    Returns:
        Search results grouped by knowledge_articles, incident_patterns,
        and resolution_examples.
    """
    settings = load_settings()
    result = search_knowledge_base(
        settings=settings,
        query_text=query_text,
        limit=limit,
    )

    logger.info(
        "ADK tool search_knowledge completed. query=%s total_matches=%d",
        query_text,
        result.get("total_matches", 0),
    )
    return result
