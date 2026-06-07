"""Orchestrator-level confidence scoring across all workflow agents."""

from src.orchestrator.workflow_helpers import extract_agent_analysis

CONFIDENCE_SIGNAL_WEIGHTS = {
    "runbook_found": 10,
    "dag_context_found": 10,
    "failed_task_identified": 10,
    "kb_pattern_matched": 20,
    "kb_resolution_example": 10,
    "rag_matches_found": 10,
    "root_cause_agrees_with_sources": 15,
    "resolution_steps_available": 10,
    "agent_handoff_reused": 5,
}

FAILED_STEP_PENALTY = 5


def confidence_label_from_percentage(percentage: float) -> str:
    """Map a 0-100 percentage to high, medium, or low."""
    if percentage >= 70:
        return "high"
    if percentage >= 40:
        return "medium"
    return "low"


def build_confidence_signal(
    name: str,
    met: bool,
    detail: str,
    weight: int | None = None,
) -> dict:
    """Create one confidence signal record."""
    signal_weight = weight if weight is not None else CONFIDENCE_SIGNAL_WEIGHTS.get(name, 0)
    return {
        "name": name,
        "met": met,
        "weight": signal_weight,
        "points_awarded": signal_weight if met else 0,
        "detail": detail,
    }


def collect_confidence_signals(context: dict) -> list[dict]:
    """
    Collect confidence signals from every completed workflow step.

    Each signal represents evidence that supports (or weakens) the
    orchestrator's overall confidence in the diagnosis and resolution plan.
    """
    signals = []

    runbook_step = context.get("step_results", {}).get("lookup_runbook", {})
    dag_step = context.get("step_results", {}).get("retrieve_dag_context", {})
    dag_agent_analysis = extract_agent_analysis(context, "analyze_dag_context")
    kb_agent_analysis = extract_agent_analysis(context, "search_knowledge_base")
    root_cause_analysis = extract_agent_analysis(context, "root_cause_analysis")
    resolution_analysis = extract_agent_analysis(context, "generate_resolution")

    runbook_data = runbook_step.get("runbook_result", {})
    dag_data = dag_step.get("dag_context_result", {})

    signals.append(
        build_confidence_signal(
            name="runbook_found",
            met=bool(runbook_data.get("found")),
            detail=(
                f"Runbook mapped for DAG '{runbook_data.get('dag_id', 'unknown')}'."
                if runbook_data.get("found")
                else "No runbook mapping found for this DAG."
            ),
        )
    )

    signals.append(
        build_confidence_signal(
            name="dag_context_found",
            met=bool(dag_data.get("found")),
            detail=(
                f"DAG source context loaded ({dag_data.get('dag_file_name', 'unknown')})."
                if dag_data.get("found")
                else "DAG source code could not be loaded."
            ),
        )
    )

    failed_task = dag_agent_analysis.get("failed_task_analysis", {})
    signals.append(
        build_confidence_signal(
            name="failed_task_identified",
            met=bool(failed_task.get("found")),
            detail=(
                f"Failed task '{failed_task.get('task_id')}' identified in task group "
                f"'{failed_task.get('task_group', 'unknown')}'."
                if failed_task.get("found")
                else "Failed task could not be located in DAG source."
            ),
        )
    )

    top_pattern = kb_agent_analysis.get("sqlite_analysis", {}).get("top_incident_pattern")
    if not top_pattern:
        top_pattern = kb_agent_analysis.get("top_incident_pattern")

    signals.append(
        build_confidence_signal(
            name="kb_pattern_matched",
            met=bool(top_pattern),
            detail=(
                f"Knowledge base pattern '{top_pattern.get('pattern_name')}' matched."
                if top_pattern
                else "No incident pattern matched in the knowledge base."
            ),
        )
    )

    top_resolution = kb_agent_analysis.get("sqlite_analysis", {}).get("top_resolution_example")
    if not top_resolution:
        top_resolution = kb_agent_analysis.get("top_resolution_example")

    signals.append(
        build_confidence_signal(
            name="kb_resolution_example",
            met=bool(top_resolution),
            detail=(
                f"Resolution example '{top_resolution.get('title')}' available."
                if top_resolution
                else "No resolution example found in the knowledge base."
            ),
        )
    )

    rag_match_count = kb_agent_analysis.get("rag_match_count", 0)
    signals.append(
        build_confidence_signal(
            name="rag_matches_found",
            met=rag_match_count > 0,
            detail=(
                f"RAG retrieval returned {rag_match_count} semantic matches."
                if rag_match_count > 0
                else "RAG retrieval was not used or returned no matches."
            ),
        )
    )

    agreeing_sources = root_cause_analysis.get("agreeing_sources", 0)
    root_cause_confidence = root_cause_analysis.get("confidence", "low")
    signals.append(
        build_confidence_signal(
            name="root_cause_agrees_with_sources",
            met=agreeing_sources >= 2 and root_cause_confidence in {"high", "medium"},
            detail=(
                f"Root Cause Agent reports {agreeing_sources} agreeing sources "
                f"with {root_cause_confidence} confidence."
            ),
        )
    )

    recommended_steps = resolution_analysis.get("recommended_steps", [])
    signals.append(
        build_confidence_signal(
            name="resolution_steps_available",
            met=len(recommended_steps) > 0,
            detail=(
                f"Resolution Agent produced {len(recommended_steps)} recommended steps."
                if recommended_steps
                else "No resolution steps were generated."
            ),
        )
    )

    root_cause_comm = (
        context.get("step_results", {})
        .get("root_cause_analysis", {})
        .get("agent_result", {})
        .get("communication", {})
    )
    resolution_comm = (
        context.get("step_results", {})
        .get("generate_resolution", {})
        .get("agent_result", {})
        .get("communication", {})
    )
    handoff_reused = (
        root_cause_comm.get("reused_upstream_outputs", False)
        and resolution_comm.get("reused_upstream_outputs", False)
    )
    signals.append(
        build_confidence_signal(
            name="agent_handoff_reused",
            met=handoff_reused,
            detail=(
                "Downstream agents reused upstream handoff payloads."
                if handoff_reused
                else "Agents gathered evidence independently or handoff was incomplete."
            ),
        )
    )

    failed_steps = [
        step["name"]
        for step in context.get("steps", [])
        if step.get("status") == "failed"
    ]
    for failed_step in failed_steps:
        signals.append(
            build_confidence_signal(
                name=f"failed_step_{failed_step}",
                met=False,
                detail=f"Workflow step '{failed_step}' failed.",
                weight=FAILED_STEP_PENALTY,
            )
        )

    return signals


def calculate_workflow_confidence(signals: list[dict]) -> dict:
    """
    Calculate the orchestrator-level confidence score from collected signals.

    Returns a score out of 100, a label (high/medium/low), and explanations.
    """
    positive_points = sum(
        signal["points_awarded"]
        for signal in signals
        if signal["met"] and not signal["name"].startswith("failed_step_")
    )
    penalty_points = sum(
        signal["weight"]
        for signal in signals
        if not signal["met"] and signal["name"].startswith("failed_step_")
    )

    max_positive = sum(CONFIDENCE_SIGNAL_WEIGHTS.values())
    net_score = max(0, positive_points - penalty_points)
    percentage = round((net_score / max_positive) * 100, 1) if max_positive else 0.0
    label = confidence_label_from_percentage(percentage)

    met_factors = [signal for signal in signals if signal["met"]]
    missing_factors = [
        signal for signal in signals
        if not signal["met"] and not signal["name"].startswith("failed_step_")
    ]
    penalty_factors = [
        signal for signal in signals
        if signal["name"].startswith("failed_step_")
    ]

    summary_parts = [f"Workflow confidence: {label} ({percentage}%)."]
    if met_factors:
        summary_parts.append(
            f"{len(met_factors)} supporting signals detected."
        )
    if missing_factors:
        summary_parts.append(
            f"{len(missing_factors)} evidence gaps remain."
        )
    if penalty_factors:
        summary_parts.append(
            f"{len(penalty_factors)} workflow step failures reduced confidence."
        )

    return {
        "workflow_confidence": label,
        "confidence_score": net_score,
        "max_score": max_positive,
        "confidence_percentage": percentage,
        "positive_points": positive_points,
        "penalty_points": penalty_points,
        "supporting_signals": met_factors,
        "missing_signals": missing_factors,
        "penalty_signals": penalty_factors,
        "summary": " ".join(summary_parts),
    }


def build_workflow_confidence(context: dict) -> dict:
    """
    Build the full orchestrator confidence report for a workflow run.

    Combines per-agent confidence with workflow-level signal scoring.
    """
    root_cause_analysis = extract_agent_analysis(context, "root_cause_analysis")
    resolution_analysis = extract_agent_analysis(context, "generate_resolution")
    kb_agent_analysis = extract_agent_analysis(context, "search_knowledge_base")

    signals = collect_confidence_signals(context)
    workflow_score = calculate_workflow_confidence(signals)

    return {
        "phase": "step_23_confidence_scoring",
        **workflow_score,
        "agent_confidence": {
            "root_cause": root_cause_analysis.get("confidence", "low"),
            "agreeing_sources": root_cause_analysis.get("agreeing_sources", 0),
            "knowledge_base_pattern": bool(
                kb_agent_analysis.get("sqlite_analysis", {}).get("top_incident_pattern")
                or kb_agent_analysis.get("top_incident_pattern")
            ),
            "resolution_available": bool(resolution_analysis.get("recommended_steps")),
        },
        "recommendation": build_confidence_recommendation(workflow_score["workflow_confidence"]),
    }


def build_confidence_recommendation(confidence_label: str) -> str:
    """Provide support-team guidance based on workflow confidence level."""
    if confidence_label == "high":
        return (
            "Proceed with recommended resolution steps. "
            "Validate using the provided checklist before closing the ticket."
        )
    if confidence_label == "medium":
        return (
            "Review agent outputs manually before applying fixes. "
            "Confirm root cause with the owner team if uncertain."
        )
    return (
        "Treat this as a low-confidence diagnosis. "
        "Escalate to the owner team and gather additional logs before remediation."
    )
