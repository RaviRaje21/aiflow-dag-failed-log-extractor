"""Support-team-ready incident report builder for the orchestrator workflow."""

from src.agents.dag_context_agent.analysis import build_dag_context_analysis
from src.orchestrator.agent_communication import build_communication_summary
from src.orchestrator.confidence_scoring import build_workflow_confidence
from src.orchestrator.workflow_helpers import extract_agent_analysis
from src.orchestrator.workflow_steps import get_workflow_step_definitions


def build_step_status_summary(context: dict) -> list[dict]:
    """Summarize each workflow step status for the final report."""
    summary = []
    for step in context.get("steps", []):
        step_result = context.get("step_results", {}).get(step["name"], {})
        summary.append(
            {
                "step": step["step"],
                "name": step["name"],
                "description": step["description"],
                "executor_type": step.get("executor_type"),
                "agent": step.get("agent"),
                "status": step.get("status", "pending"),
                "result_status": step_result.get("status", "not_run"),
                "agent_mode": step_result.get("mode", ""),
            }
        )
    return summary


def build_final_report_message(
    workflow_confidence: dict,
    fallback_results: dict,
) -> str:
    """Combine confidence summary, recommendation, and fallback notes."""
    parts = [
        workflow_confidence.get("summary", ""),
        workflow_confidence.get("recommendation", ""),
    ]
    if fallback_results.get("fallback_triggered"):
        parts.append(fallback_results.get("summary", ""))
    return " ".join(part for part in parts if part).strip()


def build_support_summary(
    incident: dict,
    owner_team: str,
    priority: str,
    task_group: str,
    probable_root_cause: str,
    confidence: str,
    recommended_steps: list,
    rag_enabled: bool,
) -> str:
    """Build a single support-team-ready summary paragraph."""
    parts = [
        (
            f"Incident on DAG '{incident['dag_id']}', "
            f"failed task '{incident['task_id']}'."
        ),
        f"Error: {incident['error_message']}",
    ]

    if owner_team:
        parts.append(f"Owner team: {owner_team} (priority {priority}).")
    if task_group:
        parts.append(f"Task group: {task_group}.")
    if probable_root_cause:
        confidence_text = f" ({confidence} confidence)" if confidence else ""
        parts.append(f"Probable root cause{confidence_text}: {probable_root_cause}")
    if recommended_steps:
        top_steps = "; ".join(recommended_steps[:3])
        parts.append(f"Recommended actions: {top_steps}.")
    if rag_enabled:
        parts.append("RAG semantic retrieval was used during analysis.")

    return " ".join(parts)


def build_incident_report(context: dict) -> dict:
    """
    Build the final support-team-ready output from workflow context.

    Step 23 adds orchestrator-level confidence scoring to the final report.
    """
    incident = context["incident"]
    options = context.get("options", {})

    validate_result = context["step_results"].get("validate_input", {})
    runbook_result = context["step_results"].get("lookup_runbook", {})
    dag_context_result = context["step_results"].get("retrieve_dag_context", {})

    dag_agent_analysis = extract_agent_analysis(context, "analyze_dag_context")
    kb_agent_analysis = extract_agent_analysis(context, "search_knowledge_base")
    root_cause_analysis = extract_agent_analysis(context, "root_cause_analysis")
    resolution_analysis = extract_agent_analysis(context, "generate_resolution")

    runbook_data = runbook_result.get("runbook_result", {})
    dag_data = dag_context_result.get("dag_context_result", {})

    owner_team = resolution_analysis.get("owner_team", "")
    priority = resolution_analysis.get("priority", "")
    mapping = runbook_data.get("mapping", {})
    if not owner_team and mapping:
        owner_team = mapping.get("owner_team", "")
        priority = mapping.get("priority", "")

    task_group = ""
    failed_task = dag_agent_analysis.get("failed_task_analysis", {})
    if failed_task.get("found"):
        task_group = failed_task.get("task_group", "unknown")
    elif dag_data.get("found"):
        dag_analysis = build_dag_context_analysis(dag_data, mode="dry_run")
        fallback_task = dag_analysis.get("failed_task_analysis", {})
        if fallback_task.get("found"):
            task_group = fallback_task.get("task_group", "unknown")

    workflow_confidence = build_workflow_confidence(context)
    fallback_results = context.get("fallback_results", {})

    probable_root_cause = root_cause_analysis.get("probable_root_cause", "")
    confidence = workflow_confidence.get("workflow_confidence", "low")
    agent_root_cause_confidence = root_cause_analysis.get("confidence", "low")
    recommended_steps = resolution_analysis.get("recommended_steps", [])
    validation_steps = resolution_analysis.get("validation_steps", [])
    escalation_hint = resolution_analysis.get("escalation_hint", "")
    rerun_guidance = resolution_analysis.get("rerun_guidance", "")

    rag_enabled = (
        options.get("use_rag", False)
        or context["step_results"]
        .get("search_knowledge_base", {})
        .get("agent_result", {})
        .get("rag_enabled", False)
    )

    completed_steps = [
        step["name"]
        for step in context.get("steps", [])
        if step.get("status") == "completed"
    ]
    failed_steps = [
        step["name"]
        for step in context.get("steps", [])
        if step.get("status") == "failed"
    ]

    support_summary = build_support_summary(
        incident=incident,
        owner_team=owner_team,
        priority=priority,
        task_group=task_group,
        probable_root_cause=probable_root_cause,
        confidence=confidence,
        recommended_steps=recommended_steps,
        rag_enabled=rag_enabled,
    )

    root_cause_step = context["step_results"].get("root_cause_analysis", {})
    resolution_step = context["step_results"].get("generate_resolution", {})
    root_cause_comm = root_cause_step.get("agent_result", {}).get("communication", {})
    resolution_comm = resolution_step.get("agent_result", {}).get("communication", {})

    return {
        "phase": "step_26_monitoring",
        "orchestrator": "incident_orchestrator",
        "incident_id": incident.get("incident_id", ""),
        "dag_id": incident["dag_id"],
        "task_id": incident["task_id"],
        "error_message": incident["error_message"],
        "owner_team": owner_team,
        "priority": priority,
        "task_group": task_group,
        "probable_root_cause": probable_root_cause,
        "confidence": confidence,
        "agent_root_cause_confidence": agent_root_cause_confidence,
        "workflow_confidence": workflow_confidence,
        "recommended_steps": recommended_steps,
        "validation_steps": validation_steps,
        "escalation_hint": escalation_hint,
        "rerun_guidance": rerun_guidance,
        "support_summary": support_summary,
        "workflow_status": context.get("status", "unknown"),
        "completed_steps": completed_steps,
        "failed_steps": failed_steps,
        "rag_enabled": rag_enabled,
        "step_status_summary": build_step_status_summary(context),
        "runbook_found": runbook_data.get("found", False),
        "dag_context_found": dag_data.get("found", False),
        "agent_outputs": {
            "dag_context": dag_agent_analysis,
            "knowledge_base": kb_agent_analysis,
            "root_cause": root_cause_analysis,
            "resolution": resolution_analysis,
        },
        "agent_communication": build_communication_summary(context),
        "evidence_reuse": {
            "root_cause_used_handoff": root_cause_comm.get("reused_upstream_outputs", False),
            "resolution_used_handoff": resolution_comm.get("reused_upstream_outputs", False),
        },
        "validation": validate_result,
        "runbook_lookup": runbook_result,
        "dag_context": dag_context_result,
        "planned_steps": get_workflow_step_definitions(),
        "fallback_results": fallback_results,
        "message": build_final_report_message(
            workflow_confidence=workflow_confidence,
            fallback_results=fallback_results,
        ),
        "status": "workflow_completed",
    }
