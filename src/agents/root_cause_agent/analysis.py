"""Deterministic root cause synthesis from combined incident evidence."""

from src.agents.dag_context_agent.analysis import build_dag_context_analysis
from src.agents.knowledge_base_agent.analysis import build_knowledge_base_analysis
from src.agents.runbook_agent.analysis import build_runbook_analysis


def extract_runbook_root_cause_hint(runbook_sections: dict, task_id: str) -> str:
    """Extract a root cause hint from runbook Root Cause Examples section."""
    root_cause_section = runbook_sections.get("Root Cause Examples", "")
    if not root_cause_section:
        return ""

    if task_id.strip():
        for line in root_cause_section.splitlines():
            if task_id in line:
                return line.strip().lstrip("- ").strip()

    for line in root_cause_section.splitlines():
        cleaned_line = line.strip().lstrip("- ").strip()
        if cleaned_line:
            return cleaned_line

    return ""


def extract_runbook_failure_hint(runbook_sections: dict, task_id: str) -> str:
    """Extract a failure scenario hint from the runbook."""
    failure_section = runbook_sections.get("Common Failure Scenarios", "")
    if not failure_section or not task_id.strip():
        return ""

    for line in failure_section.splitlines():
        if task_id in line:
            return line.strip().lstrip("1234567890. ").strip()

    return ""


def count_agreeing_sources(
    kb_root_cause: str,
    runbook_root_cause: str,
    error_message: str,
) -> int:
    """
    Count how many evidence sources point to a similar root cause.

    Simple keyword overlap is enough for dry-run confidence scoring.
    """
    agreeing_sources = 0
    normalized_error = error_message.lower()

    if kb_root_cause:
        agreeing_sources += 1

    if runbook_root_cause and (
        "403" in runbook_root_cause.lower()
        and "403" in normalized_error
        or "denied" in runbook_root_cause.lower()
        and "denied" in normalized_error
        or "null" in runbook_root_cause.lower()
        and "null" in normalized_error
        or "timeout" in runbook_root_cause.lower()
        and "timeout" in normalized_error
    ):
        agreeing_sources += 1

    if error_message.strip():
        agreeing_sources += 1

    return agreeing_sources


def calculate_confidence_score(agreeing_sources: int, kb_pattern_found: bool) -> str:
    """Map agreeing evidence sources to a simple confidence label."""
    if agreeing_sources >= 3 and kb_pattern_found:
        return "high"
    if agreeing_sources >= 2 and kb_pattern_found:
        return "medium"
    return "low"


def build_probable_root_cause(
    kb_root_cause: str,
    runbook_root_cause: str,
    task_id: str,
    task_group: str,
) -> str:
    """Build the final probable root cause statement."""
    if kb_root_cause and runbook_root_cause:
        return (
            f"Probable root cause for task '{task_id}' in task group '{task_group}': "
            f"{kb_root_cause} Runbook evidence: {runbook_root_cause}"
        )

    if kb_root_cause:
        return (
            f"Probable root cause for task '{task_id}' in task group '{task_group}': "
            f"{kb_root_cause}"
        )

    if runbook_root_cause:
        return (
            f"Probable root cause for task '{task_id}' in task group '{task_group}': "
            f"{runbook_root_cause}"
        )

    return (
        f"Insufficient evidence to determine a specific root cause for task '{task_id}'. "
        "Review DAG context, runbook, and knowledge base outputs manually."
    )


def build_contributing_factors(
    dag_analysis: dict,
    runbook_analysis: dict,
    kb_analysis: dict,
    runbook_failure_hint: str,
    evidence: dict | None = None,
) -> list:
    """List contributing factors from each evidence source."""
    factors = []

    failed_task = dag_analysis.get("failed_task_analysis", {})
    if failed_task.get("found"):
        factors.append(
            f"DAG context: failed task '{failed_task['task_id']}' "
            f"is in task group '{failed_task.get('task_group', 'unknown')}'."
        )

    if runbook_failure_hint:
        factors.append(f"Runbook failure scenario: {runbook_failure_hint}")

    runbook_mapping = runbook_analysis.get("mapping", {})
    if runbook_mapping:
        factors.append(
            f"Runbook owner team: {runbook_mapping.get('owner_team', 'unknown')} "
            f"(priority {runbook_mapping.get('priority', 'unknown')})."
        )

    top_pattern = kb_analysis.get("top_incident_pattern")
    if top_pattern:
        factors.append(
            f"Knowledge base pattern '{top_pattern['pattern_name']}' "
            f"({top_pattern['category']}, severity={top_pattern['severity']})."
        )

    rag_retrieval = evidence.get("rag_retrieval") if isinstance(evidence, dict) else None
    if rag_retrieval:
        matches = rag_retrieval.get("matches", [])
        if matches:
            top_rag_match = matches[0]
            factors.append(
                f"RAG retrieval match: {top_rag_match.get('source_type')} "
                f"section '{top_rag_match.get('section_title')}' "
                f"(score={top_rag_match.get('final_score', top_rag_match.get('similarity_score'))})."
            )

    return factors


def build_root_cause_analysis(
    evidence: dict,
    mode: str = "dry_run",
) -> dict:
    """
    Synthesize probable root cause from combined specialist evidence.

    Dry-run mode uses deterministic rules only (no LLM required).
    """
    dag_id = evidence.get("dag_id", "")
    task_id = evidence.get("task_id", "")
    error_message = evidence.get("error_message", "")

    dag_analysis = build_dag_context_analysis(
        evidence.get("dag_context", {}),
        mode=mode,
    )
    runbook_analysis = build_runbook_analysis(
        runbook_result=evidence.get("runbook", {}),
        task_id=task_id,
        mode=mode,
    )
    kb_analysis = build_knowledge_base_analysis(
        search_result=evidence.get("knowledge_base", {}),
        error_message=error_message,
        dag_id=dag_id,
        task_id=task_id,
        mode=mode,
    )

    runbook_sections = evidence.get("runbook", {}).get("sections", {})
    runbook_root_cause = extract_runbook_root_cause_hint(runbook_sections, task_id)
    runbook_failure_hint = extract_runbook_failure_hint(runbook_sections, task_id)

    top_pattern = kb_analysis.get("top_incident_pattern") or {}
    kb_root_cause = top_pattern.get("typical_root_cause", "")

    failed_task = dag_analysis.get("failed_task_analysis", {})
    task_group = failed_task.get("task_group", "unknown")

    agreeing_sources = count_agreeing_sources(
        kb_root_cause=kb_root_cause,
        runbook_root_cause=runbook_root_cause,
        error_message=error_message,
    )
    confidence = calculate_confidence_score(
        agreeing_sources=agreeing_sources,
        kb_pattern_found=bool(top_pattern),
    )

    probable_root_cause = build_probable_root_cause(
        kb_root_cause=kb_root_cause,
        runbook_root_cause=runbook_root_cause,
        task_id=task_id,
        task_group=task_group,
    )

    contributing_factors = build_contributing_factors(
        dag_analysis=dag_analysis,
        runbook_analysis=runbook_analysis,
        kb_analysis=kb_analysis,
        runbook_failure_hint=runbook_failure_hint,
        evidence=evidence,
    )

    rag_analysis = {}
    if evidence.get("rag_retrieval"):
        rag_analysis = evidence["rag_retrieval"].get("analysis", {})

    summary_parts = [
        f"Root cause analysis for DAG '{dag_id}', task '{task_id}'.",
        f"Confidence: {confidence}.",
        probable_root_cause,
    ]

    return {
        "agent": "root_cause_agent",
        "mode": mode,
        "summary": " ".join(summary_parts),
        "dag_id": dag_id,
        "task_id": task_id,
        "error_message": error_message,
        "probable_root_cause": probable_root_cause,
        "confidence": confidence,
        "agreeing_sources": agreeing_sources,
        "contributing_factors": contributing_factors,
        "evidence_sources": {
            "dag_context": dag_analysis,
            "runbook": runbook_analysis,
            "knowledge_base": kb_analysis,
            "rag_retrieval": rag_analysis,
        },
        "rag_enabled": evidence.get("rag_enabled", False),
        "runbook_root_cause_hint": runbook_root_cause,
        "knowledge_base_root_cause": kb_root_cause,
        "status": "completed",
    }
