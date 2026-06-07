"""Shared ADK tool for vector-based RAG retrieval."""

from src.config.settings import load_settings
from src.logging_setup import get_logger
from src.rag.retrieval.helpers import should_use_api_embeddings_for_rag
from src.rag.retrieval.pipeline import retrieve_context

logger = get_logger("agents.shared.rag_tool")


def retrieve_similar_context(
    error_message: str,
    dag_id: str = "",
    task_id: str = "",
    limit: int = 5,
    source_type: str = "",
) -> dict:
    """
    Retrieve semantically similar document chunks from the vector store.

    This function is registered as an ADK tool. Agents call it to supplement
    SQLite keyword search with vector-based RAG retrieval over runbooks,
    DAG source code, and knowledge base articles.

    Args:
        error_message: Error text from the failed Airflow task.
        dag_id: Airflow DAG identifier.
        task_id: Failed task identifier.
        limit: Maximum number of retrieval matches.
        source_type: Optional filter: runbook, dag, knowledge_base.

    Returns:
        Retrieval result with ranked matches and analysis summary.
    """
    settings = load_settings()
    use_api = should_use_api_embeddings_for_rag(settings)

    result = retrieve_context(
        settings=settings,
        error_message=error_message,
        dag_id=dag_id,
        task_id=task_id,
        source_type=source_type,
        limit=limit,
        use_api=use_api,
    )

    logger.info(
        "ADK tool retrieve_similar_context completed. dag_id=%s matches=%d mode=%s",
        dag_id,
        result.get("match_count", 0),
        result.get("mode", "unknown"),
    )
    return result
