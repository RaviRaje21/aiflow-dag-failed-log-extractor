"""Shared helpers for passing structured context between specialist agents."""

from src.logging_setup import get_logger

logger = get_logger("agents.shared.handoff")


def extract_agent_result(context: dict, step_name: str) -> dict:
    """Return the agent_result dictionary from one workflow step."""
    step_result = context.get("step_results", {}).get(step_name, {})
    return step_result.get("agent_result", {})


def build_knowledge_base_payload(kb_agent_result: dict) -> dict:
    """Normalize Knowledge Base Agent output into evidence-compatible shape."""
    tool_result = kb_agent_result.get("tool_result", {})
    search_query = kb_agent_result.get("search_query", "")
    if search_query and "search_query" not in tool_result:
        tool_result = dict(tool_result)
        tool_result["search_query"] = search_query
    return tool_result


def build_shared_evidence_from_workflow(context: dict) -> dict:
    """
    Assemble incident evidence from completed workflow steps.

    Reuses outputs from tool steps and earlier agents instead of
    re-querying DAG context, runbooks, knowledge base, or RAG.
    """
    incident = context["incident"]
    options = context.get("options", {})

    runbook_step = context.get("step_results", {}).get("lookup_runbook", {})
    dag_step = context.get("step_results", {}).get("retrieve_dag_context", {})
    kb_step = context.get("step_results", {}).get("search_knowledge_base", {})

    runbook_result = runbook_step.get("runbook_result", {})
    dag_context_result = dag_step.get("dag_context_result", {})
    kb_agent_result = kb_step.get("agent_result", {})

    knowledge_base_result = build_knowledge_base_payload(kb_agent_result)
    rag_result = kb_agent_result.get("rag_result")
    use_rag = options.get("use_rag", False)

    return {
        "dag_id": incident["dag_id"],
        "task_id": incident["task_id"],
        "error_message": incident["error_message"],
        "dag_context": dag_context_result,
        "runbook": runbook_result,
        "knowledge_base": knowledge_base_result,
        "search_query": knowledge_base_result.get("search_query", ""),
        "rag_retrieval": rag_result,
        "rag_enabled": use_rag and rag_result is not None,
        "evidence_source": "agent_handoff",
        "status": "ok",
    }


def build_prior_analyses_for_root_cause(context: dict) -> dict:
    """Collect specialist analyses already produced upstream."""
    dag_agent = extract_agent_result(context, "analyze_dag_context")
    kb_agent = extract_agent_result(context, "search_knowledge_base")

    return {
        "dag_context": dag_agent.get("analysis", {}),
        "knowledge_base": kb_agent.get("analysis", {}),
    }


def handoff_evidence_is_complete(handoff: dict) -> bool:
    """Return True when a handoff contains the minimum evidence fields."""
    evidence = handoff.get("evidence", {})
    if not evidence:
        return False

    dag_context = evidence.get("dag_context", {})
    runbook = evidence.get("runbook", {})
    knowledge_base = evidence.get("knowledge_base", {})

    if not dag_context.get("found") and not dag_context.get("dag_id"):
        return False
    if not runbook.get("found") and not runbook.get("dag_id"):
        return False
    if not knowledge_base:
        return False

    return True


def build_handoff_for_root_cause(context: dict) -> dict:
    """
    Build the handoff payload passed to the Root Cause Agent.

    Sources:
    - Step 2 lookup_runbook
    - Step 3 retrieve_dag_context
    - Step 4 analyze_dag_context analysis
    - Step 5 search_knowledge_base tool_result + rag_result
    """
    evidence = build_shared_evidence_from_workflow(context)
    prior_analyses = build_prior_analyses_for_root_cause(context)

    return {
        "handoff_type": "workflow_to_root_cause",
        "from_steps": [
            "lookup_runbook",
            "retrieve_dag_context",
            "analyze_dag_context",
            "search_knowledge_base",
        ],
        "to_agent": "root_cause_agent",
        "evidence": evidence,
        "prior_analyses": prior_analyses,
        "reused_sources": True,
    }


def build_handoff_for_resolution(context: dict) -> dict:
    """
    Build the handoff payload passed to the Resolution Agent.

    Sources:
    - Root Cause Agent evidence and analysis from Step 6
    """
    root_cause_step = context.get("step_results", {}).get("root_cause_analysis", {})
    root_cause_agent = root_cause_step.get("agent_result", {})

    return {
        "handoff_type": "root_cause_to_resolution",
        "from_agent": "root_cause_agent",
        "to_agent": "resolution_agent",
        "from_step": "root_cause_analysis",
        "evidence": root_cause_agent.get("evidence", {}),
        "root_cause_analysis": root_cause_agent.get("analysis", {}),
        "reused_sources": True,
    }


def build_handoff_record(
    from_agent: str,
    to_agent: str,
    from_step: str,
    payload_keys: list,
    reused_sources: bool,
) -> dict:
    """Create one entry for the workflow communication log."""
    return {
        "from_agent": from_agent,
        "to_agent": to_agent,
        "from_step": from_step,
        "payload_keys": payload_keys,
        "reused_sources": reused_sources,
    }
