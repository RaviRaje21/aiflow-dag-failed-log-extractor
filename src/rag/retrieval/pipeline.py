"""Main retrieval pipeline for Phase 3 RAG."""

from src.logging_setup import get_logger
from src.rag.retrieval.enricher import enrich_retrieval_matches
from src.rag.retrieval.formatter import apply_incident_ranking
from src.rag.retrieval.formatter import build_retrieval_analysis
from src.rag.retrieval.formatter import filter_matches_by_dag_id
from src.rag.retrieval.query_builder import build_retrieval_filters
from src.rag.retrieval.query_builder import build_retrieval_query
from src.rag.vector_store.pipeline import search_vector_store

logger = get_logger("rag.retrieval.pipeline")


def retrieve_context(
    settings: dict,
    error_message: str,
    dag_id: str = "",
    task_id: str = "",
    source_type: str = "",
    limit: int = 5,
    use_api: bool = False,
    prefer_incident_dag: bool = True,
) -> dict:
    """
    Run the full retrieval pipeline for an incident.

    Steps:
    1. Build retrieval query from error, DAG, and task context
    2. Search the vector store
    3. Enrich matches with full chunk text
    4. Re-rank and optionally prefer incident DAG matches
    5. Format support-team-ready retrieval output

    Args:
        settings: Application settings.
        error_message: Error text from the failed Airflow task.
        dag_id: Airflow DAG identifier.
        task_id: Failed task identifier.
        source_type: Optional filter: runbook, dag, knowledge_base.
        limit: Maximum number of matches to return.
        use_api: When True, embed query with Google GenAI API.
        prefer_incident_dag: When True, prioritize chunks for the incident DAG.

    Returns:
        Retrieval result dictionary.
    """
    query = build_retrieval_query(
        error_message=error_message,
        dag_id=dag_id,
        task_id=task_id,
    )
    filters = build_retrieval_filters(
        dag_id=dag_id,
        task_id=task_id,
        source_type=source_type,
    )

    search_limit = max(limit * 2, limit)
    search_result = search_vector_store(
        settings=settings,
        query_text=query,
        limit=search_limit,
        source_type=source_type,
        use_api=use_api,
    )

    matches = enrich_retrieval_matches(
        settings=settings,
        matches=search_result.get("matches", []),
    )
    matches = apply_incident_ranking(matches=matches, filters=filters)

    if prefer_incident_dag and dag_id.strip():
        matches = filter_matches_by_dag_id(matches, dag_id)

    matches = matches[:limit]

    analysis = build_retrieval_analysis(
        query=query,
        matches=matches,
        filters=filters,
        mode="api" if use_api else "dry_run",
    )

    logger.info(
        "Retrieval pipeline completed. dag_id=%s task_id=%s matches=%d",
        dag_id,
        task_id,
        len(matches),
    )

    return {
        "phase": "step_18_retrieval",
        "mode": "api" if use_api else "dry_run",
        "dag_id": dag_id,
        "task_id": task_id,
        "error_message": error_message,
        "query": query,
        "filters": filters,
        "match_count": len(matches),
        "matches": matches,
        "analysis": analysis,
        "vector_store_path": search_result.get("vector_store_path"),
        "status": "completed",
    }
