"""ADK tool function for gathering resolution context."""

from src.agents.root_cause_agent.analysis import build_root_cause_analysis
from src.agents.root_cause_agent.tool import gather_incident_evidence_with_rag
from src.logging_setup import get_logger

logger = get_logger("agents.resolution.tool")


def gather_resolution_context_from_handoff(agent_handoff: dict) -> dict:
    """
    Build resolution context from a Root Cause Agent handoff payload.

    Reuses evidence and root cause analysis passed by the orchestrator.
    """
    evidence = agent_handoff.get("evidence", {})
    root_cause_analysis = agent_handoff.get("root_cause_analysis", {})

    if not evidence:
        raise ValueError("agent_handoff must include evidence from root cause step.")
    if not root_cause_analysis:
        raise ValueError(
            "agent_handoff must include root_cause_analysis from root cause step."
        )

    logger.info(
        "Resolution context assembled from agent handoff. dag_id=%s task_id=%s",
        evidence.get("dag_id"),
        evidence.get("task_id"),
    )

    return {
        "dag_id": evidence.get("dag_id", ""),
        "task_id": evidence.get("task_id", ""),
        "error_message": evidence.get("error_message", ""),
        "evidence": evidence,
        "root_cause_analysis": root_cause_analysis,
        "context_source": "agent_handoff",
        "handoff_type": agent_handoff.get("handoff_type", "unknown"),
        "status": "ok",
    }


def gather_resolution_context(
    dag_id: str,
    task_id: str,
    error_message: str,
    search_limit: int = 5,
    use_rag: bool = False,
    use_api: bool = False,
    settings: dict | None = None,
) -> dict:
    """
    Gather evidence and root cause analysis for resolution planning.

    This function is registered as an ADK tool. The Resolution Agent calls it
    to collect root cause conclusions plus runbook and knowledge base guidance.

    Args:
        dag_id: Airflow DAG identifier.
        task_id: Failed task identifier.
        error_message: Error text from Airflow logs.
        search_limit: Maximum knowledge base rows per table.

    Returns:
        Combined context with evidence and root cause analysis.
    """
    if settings is None:
        from src.config.settings import load_settings
        settings = load_settings()

    evidence = gather_incident_evidence_with_rag(
        settings=settings,
        dag_id=dag_id,
        task_id=task_id,
        error_message=error_message,
        search_limit=search_limit,
        use_rag=use_rag,
        use_api=use_api,
    )
    root_cause_analysis = build_root_cause_analysis(
        evidence=evidence,
        mode="dry_run",
    )

    logger.info(
        "ADK tool gather_resolution_context completed. dag_id=%s task_id=%s",
        dag_id,
        task_id,
    )

    return {
        "dag_id": dag_id,
        "task_id": task_id,
        "error_message": evidence.get("error_message", ""),
        "evidence": evidence,
        "root_cause_analysis": root_cause_analysis,
        "status": "ok",
    }
