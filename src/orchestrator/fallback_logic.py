"""Fallback strategies when workflow confidence is low or evidence is incomplete."""

from src.knowledge_base.queries import search_knowledge_base
from src.logging_setup import get_logger
from src.orchestrator.confidence_scoring import build_workflow_confidence
from src.orchestrator.workflow_helpers import extract_agent_analysis
from src.rag.retrieval.helpers import should_use_api_embeddings_for_rag
from src.rag.retrieval.pipeline import retrieve_context

logger = get_logger("orchestrator.fallback")


def kb_pattern_was_matched(context: dict) -> bool:
    """Return True when the Knowledge Base Agent found an incident pattern."""
    kb_analysis = extract_agent_analysis(context, "search_knowledge_base")
    top_pattern = kb_analysis.get("sqlite_analysis", {}).get("top_incident_pattern")
    if not top_pattern:
        top_pattern = kb_analysis.get("top_incident_pattern")
    return bool(top_pattern)


def rag_was_used(context: dict) -> bool:
    """Return True when RAG retrieval was used during the workflow."""
    options = context.get("options", {})
    if options.get("use_rag"):
        return True

    kb_agent = (
        context.get("step_results", {})
        .get("search_knowledge_base", {})
        .get("agent_result", {})
    )
    return bool(kb_agent.get("rag_enabled")) or bool(kb_agent.get("rag_result"))


def evaluate_fallback_triggers(context: dict, workflow_confidence: dict) -> list[dict]:
    """
    Decide which fallback conditions are active for this workflow run.

    Fallbacks trigger when confidence is not high or key evidence is missing.
    """
    triggers = []
    confidence_label = workflow_confidence.get("workflow_confidence", "low")

    if confidence_label in {"low", "medium"}:
        triggers.append(
            {
                "trigger": "low_workflow_confidence",
                "detail": (
                    f"Workflow confidence is '{confidence_label}' "
                    f"({workflow_confidence.get('confidence_percentage', 0)}%)."
                ),
            }
        )

    if not kb_pattern_was_matched(context):
        triggers.append(
            {
                "trigger": "kb_pattern_missing",
                "detail": "No incident pattern matched during knowledge base search.",
            }
        )

    if not rag_was_used(context):
        triggers.append(
            {
                "trigger": "rag_not_used",
                "detail": "Vector RAG retrieval was not used; supplemental search available.",
            }
        )

    failed_steps = [
        step["name"]
        for step in context.get("steps", [])
        if step.get("status") == "failed"
    ]
    if failed_steps:
        triggers.append(
            {
                "trigger": "workflow_step_failures",
                "detail": f"Workflow steps failed: {', '.join(failed_steps)}.",
            }
        )

    return triggers


def should_run_fallbacks(triggers: list[dict]) -> bool:
    """Return True when at least one fallback trigger is active."""
    return len(triggers) > 0


def determine_fallback_strategies(triggers: list[dict], context: dict) -> list[str]:
    """Map active triggers to fallback strategy names."""
    strategies = []
    trigger_names = {trigger["trigger"] for trigger in triggers}

    if "kb_pattern_missing" in trigger_names or "low_workflow_confidence" in trigger_names:
        strategies.append("broader_kb_search")

    if "rag_not_used" in trigger_names:
        strategies.append("rag_supplemental")

    if (
        "low_workflow_confidence" in trigger_names
        or "workflow_step_failures" in trigger_names
        or "kb_pattern_missing" in trigger_names
    ):
        strategies.append("manual_escalation")

    # Preserve order while removing duplicates.
    ordered_unique = []
    for strategy in strategies:
        if strategy not in ordered_unique:
            ordered_unique.append(strategy)

    return ordered_unique


def execute_broader_kb_fallback(context: dict) -> dict:
    """
    Fallback 1: run a broader SQLite knowledge base search.

    Uses the full error message plus DAG and task context instead of
    only a short error signature.
    """
    incident = context["incident"]
    settings = context["settings"]
    options = context.get("options", {})
    search_limit = options.get("search_limit", 5)

    broader_query = (
        f"{incident['error_message']} "
        f"{incident['task_id']} "
        f"{incident['dag_id']}"
    ).strip()

    search_result = search_knowledge_base(
        settings=settings,
        query_text=broader_query,
        limit=search_limit,
    )

    status = "completed" if search_result.get("total_matches", 0) > 0 else "no_matches"
    logger.info(
        "Broader KB fallback finished. query=%s total_matches=%d status=%s",
        broader_query,
        search_result.get("total_matches", 0),
        status,
    )

    return {
        "strategy": "broader_kb_search",
        "status": status,
        "query": broader_query,
        "total_matches": search_result.get("total_matches", 0),
        "incident_patterns": search_result.get("incident_patterns", []),
        "resolution_examples": search_result.get("resolution_examples", []),
        "result": search_result,
    }


def vector_store_is_available(settings: dict) -> bool:
    """Return True when the vector store exists and has indexed chunks."""
    try:
        from src.rag.vector_store.pipeline import get_vector_store_stats

        stats = get_vector_store_stats(settings)
        return stats.get("chunk_count", 0) > 0
    except Exception:
        return False


def execute_rag_supplemental_fallback(context: dict) -> dict:
    """
    Fallback 2: run vector RAG retrieval when it was not used in the main workflow.

    Adds semantic matches from runbooks, DAG code, and knowledge articles.
    """
    settings = context["settings"]
    incident = context["incident"]
    options = context.get("options", {})

    if rag_was_used(context):
        return {
            "strategy": "rag_supplemental",
            "status": "skipped",
            "reason": "RAG was already used in the primary workflow.",
        }

    if not vector_store_is_available(settings):
        return {
            "strategy": "rag_supplemental",
            "status": "skipped",
            "reason": "Vector store is empty or unavailable.",
        }

    use_api = should_use_api_embeddings_for_rag(settings, options.get("use_api", False))
    rag_result = retrieve_context(
        settings=settings,
        error_message=incident["error_message"],
        dag_id=incident["dag_id"],
        task_id=incident["task_id"],
        limit=options.get("search_limit", 5),
        use_api=use_api,
    )

    match_count = rag_result.get("match_count", 0)
    status = "completed" if match_count > 0 else "no_matches"
    logger.info(
        "RAG supplemental fallback finished. matches=%d status=%s",
        match_count,
        status,
    )

    return {
        "strategy": "rag_supplemental",
        "status": status,
        "match_count": match_count,
        "mode": rag_result.get("mode", "dry_run"),
        "top_matches": rag_result.get("analysis", {}).get("top_matches", []),
        "result": rag_result,
    }


def execute_manual_escalation_fallback(context: dict) -> dict:
    """
    Fallback 3: provide manual escalation guidance from the runbook.

    Used when automated diagnosis confidence is insufficient.
    """
    runbook_step = context.get("step_results", {}).get("lookup_runbook", {})
    runbook_data = runbook_step.get("runbook_result", {})
    mapping = runbook_data.get("mapping", {})
    sections = runbook_data.get("sections", {})

    owner_team = mapping.get("owner_team", "unknown")
    priority = mapping.get("priority", "unknown")
    escalation_matrix = sections.get("Escalation Matrix", "")
    recovery_procedures = sections.get("Recovery Procedures", "")

    guidance = (
        f"Escalate incident to owner team '{owner_team}' (priority {priority}). "
        "Manual investigation required before applying automated remediation."
    )

    if not runbook_data.get("found"):
        return {
            "strategy": "manual_escalation",
            "status": "limited",
            "owner_team": owner_team,
            "priority": priority,
            "guidance": (
                "Runbook not found. Escalate to platform on-call and "
                "gather additional Airflow task logs manually."
            ),
            "escalation_matrix": "",
            "recovery_procedures": "",
        }

    return {
        "strategy": "manual_escalation",
        "status": "completed",
        "owner_team": owner_team,
        "priority": priority,
        "guidance": guidance,
        "escalation_matrix": escalation_matrix,
        "recovery_procedures": recovery_procedures,
    }


FALLBACK_EXECUTORS = {
    "broader_kb_search": execute_broader_kb_fallback,
    "rag_supplemental": execute_rag_supplemental_fallback,
    "manual_escalation": execute_manual_escalation_fallback,
}


def execute_fallback_strategy(strategy: str, context: dict) -> dict:
    """Run one fallback strategy by name."""
    executor = FALLBACK_EXECUTORS.get(strategy)
    if executor is None:
        return {
            "strategy": strategy,
            "status": "failed",
            "error": f"Unknown fallback strategy: {strategy}",
        }
    return executor(context)


def build_fallback_summary(
    context: dict,
    triggers: list[dict],
    actions: list[dict],
) -> dict:
    """Build a summary of fallback activity for the incident report."""
    successful_actions = [
        action for action in actions
        if action.get("status") in {"completed", "limited"}
    ]
    supplemental_matches = 0
    for action in actions:
        if action.get("strategy") == "broader_kb_search":
            supplemental_matches += action.get("total_matches", 0)
        if action.get("strategy") == "rag_supplemental":
            supplemental_matches += action.get("match_count", 0)

    return {
        "phase": "step_24_fallback_logic",
        "fallback_triggered": len(triggers) > 0,
        "trigger_count": len(triggers),
        "triggers": triggers,
        "actions_attempted": len(actions),
        "actions_successful": len(successful_actions),
        "supplemental_evidence_found": supplemental_matches > 0,
        "actions": actions,
        "summary": (
            f"Fallback logic ran {len(actions)} strategies after detecting "
            f"{len(triggers)} trigger(s). "
            f"{len(successful_actions)} provided supplemental guidance."
        ),
    }


def apply_workflow_fallbacks(context: dict) -> dict:
    """
    Evaluate triggers and run fallback strategies for a completed workflow.

    Called after the main workflow steps finish. Results are stored on the
    workflow context for the final incident report.
    """
    workflow_confidence = build_workflow_confidence(context)
    triggers = evaluate_fallback_triggers(context, workflow_confidence)

    if not should_run_fallbacks(triggers):
        summary = {
            "phase": "step_24_fallback_logic",
            "fallback_triggered": False,
            "trigger_count": 0,
            "triggers": [],
            "actions_attempted": 0,
            "actions_successful": 0,
            "supplemental_evidence_found": False,
            "actions": [],
            "summary": "No fallback strategies were required.",
        }
        context["fallback_results"] = summary
        return summary

    strategies = determine_fallback_strategies(triggers, context)
    actions = []
    for strategy in strategies:
        logger.info("Running fallback strategy: %s", strategy)
        action_result = execute_fallback_strategy(strategy, context)
        actions.append(action_result)

    summary = build_fallback_summary(context, triggers, actions)
    context["fallback_results"] = summary

    logger.info(
        "Workflow fallbacks completed. triggers=%d actions=%d",
        len(triggers),
        len(actions),
    )
    return summary
