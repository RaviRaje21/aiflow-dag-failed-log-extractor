"""ADK tool function for gathering incident evidence from all sources."""

from src.agents.dag_context_agent.tool import get_dag_context
from src.agents.knowledge_base_agent.analysis import build_knowledge_search_query
from src.agents.knowledge_base_agent.tool import search_knowledge
from src.agents.runbook_agent.tool import get_runbook
from src.logging_setup import get_logger
from src.rag.retrieval.helpers import should_use_api_embeddings_for_rag
from src.rag.retrieval.pipeline import retrieve_context

logger = get_logger("agents.root_cause.tool")


def search_knowledge_for_incident(
    error_message: str,
    dag_id: str,
    task_id: str,
    search_limit: int,
) -> dict:
    """
    Search the knowledge base and follow up by pattern name when needed.

    This mirrors the multi-step search behavior used by the Knowledge Base Agent.
    """
    search_query = build_knowledge_search_query(
        error_message=error_message,
        dag_id=dag_id,
        task_id=task_id,
    )
    search_result = search_knowledge(
        query_text=search_query,
        limit=search_limit,
    )

    incident_patterns = search_result.get("incident_patterns", [])
    resolution_examples = search_result.get("resolution_examples", [])
    if incident_patterns and not resolution_examples:
        pattern_name = incident_patterns[0]["pattern_name"]
        follow_up_result = search_knowledge(
            query_text=pattern_name,
            limit=search_limit,
        )
        search_result["resolution_examples"] = follow_up_result.get(
            "resolution_examples", []
        )
        search_result["knowledge_articles"] = (
            search_result.get("knowledge_articles", [])
            + follow_up_result.get("knowledge_articles", [])
        )
        search_result["total_matches"] = (
            len(search_result.get("knowledge_articles", []))
            + len(search_result.get("incident_patterns", []))
            + len(search_result.get("resolution_examples", []))
        )
        search_result["follow_up_query"] = pattern_name

    search_result["search_query"] = search_query
    return search_result


def gather_incident_evidence(
    dag_id: str,
    task_id: str,
    error_message: str,
    search_limit: int = 5,
) -> dict:
    """
    Gather evidence from DAG context, runbook, and knowledge base.

    This function is registered as an ADK tool. The Root Cause Analysis Agent
    calls it to collect all inputs needed for root cause synthesis.

    Args:
        dag_id: Airflow DAG identifier.
        task_id: Failed task identifier.
        error_message: Error text from Airflow logs.
        search_limit: Maximum knowledge base rows per table.

    Returns:
        Combined evidence dictionary from all three specialist data sources.
    """
    normalized_error = error_message.strip()
    if not normalized_error:
        raise ValueError("error_message is required for root cause analysis.")

    dag_context_result = get_dag_context(dag_id=dag_id, task_id=task_id)
    runbook_result = get_runbook(dag_id=dag_id)
    knowledge_base_result = search_knowledge_for_incident(
        error_message=normalized_error,
        dag_id=dag_id,
        task_id=task_id,
        search_limit=search_limit,
    )

    logger.info(
        "ADK tool gather_incident_evidence completed. dag_id=%s task_id=%s",
        dag_id,
        task_id,
    )

    return {
        "dag_id": dag_id,
        "task_id": task_id,
        "error_message": normalized_error,
        "dag_context": dag_context_result,
        "runbook": runbook_result,
        "knowledge_base": knowledge_base_result,
        "search_query": knowledge_base_result.get("search_query", ""),
        "status": "ok",
    }


def gather_incident_evidence_from_handoff(agent_handoff: dict) -> dict:
    """
    Build incident evidence from a structured agent handoff payload.

    Used when the orchestrator passes upstream workflow outputs to the
    Root Cause Agent instead of re-running tool calls.
    """
    evidence = dict(agent_handoff.get("evidence", {}))
    if not evidence:
        raise ValueError("agent_handoff must include an evidence dictionary.")

    evidence["evidence_source"] = "agent_handoff"
    evidence["handoff_type"] = agent_handoff.get("handoff_type", "unknown")
    evidence["prior_analyses"] = agent_handoff.get("prior_analyses", {})
    evidence["status"] = "ok"

    logger.info(
        "Evidence assembled from agent handoff. dag_id=%s task_id=%s handoff_type=%s",
        evidence.get("dag_id"),
        evidence.get("task_id"),
        evidence.get("handoff_type"),
    )
    return evidence


def gather_incident_evidence_with_rag(
    settings: dict,
    dag_id: str,
    task_id: str,
    error_message: str,
    search_limit: int = 5,
    use_rag: bool = False,
    use_api: bool = False,
) -> dict:
    """
    Gather incident evidence with optional vector RAG retrieval.

    Used by agent runners when --use-rag is enabled.
    """
    evidence = gather_incident_evidence(
        dag_id=dag_id,
        task_id=task_id,
        error_message=error_message,
        search_limit=search_limit,
    )

    if use_rag:
        evidence["rag_retrieval"] = retrieve_context(
            settings=settings,
            error_message=error_message,
            dag_id=dag_id,
            task_id=task_id,
            limit=search_limit,
            use_api=should_use_api_embeddings_for_rag(settings, use_api),
        )
        evidence["rag_enabled"] = True
    else:
        evidence["rag_retrieval"] = None
        evidence["rag_enabled"] = False

    return evidence
