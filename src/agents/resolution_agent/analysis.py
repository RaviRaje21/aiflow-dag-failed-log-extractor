"""Deterministic resolution planning from root cause and guidance sources."""

import re


def parse_numbered_steps(text: str) -> list:
    """Parse numbered or bulleted steps from a multi-line text block."""
    if not text.strip():
        return []

    steps = []
    for line in text.splitlines():
        cleaned_line = line.strip()
        if not cleaned_line:
            continue

        numbered_match = re.match(r"^\d+\.\s+(.*)$", cleaned_line)
        if numbered_match:
            steps.append(numbered_match.group(1).strip())
            continue

        if cleaned_line.startswith("- "):
            steps.append(cleaned_line[2:].strip())

    if not steps:
        return [text.strip()]

    return steps


def extract_runbook_resolution_section(sections: dict, task_id: str) -> str:
    """
    Extract the task-specific resolution section from runbook markdown.

    Runbook resolution steps are grouped under headings like:
    ### For `load_to_bigquery` 403 Access Denied
    """
    resolution_steps_section = sections.get("Resolution Steps", "")
    if not resolution_steps_section or not task_id.strip():
        return resolution_steps_section

    parts = resolution_steps_section.split("###")
    for part in parts:
        if task_id in part:
            return part.strip()

    return resolution_steps_section


def extract_runbook_escalation_hint(sections: dict, error_message: str) -> str:
    """Extract a relevant escalation row from the runbook escalation matrix."""
    escalation_section = sections.get("Escalation Matrix", "")
    if not escalation_section:
        return ""

    normalized_error = error_message.lower()
    for line in escalation_section.splitlines():
        cleaned_line = line.strip()
        if not cleaned_line.startswith("|"):
            continue
        if cleaned_line.startswith("|-"):
            continue

        if "iam" in normalized_error or "403" in normalized_error or "denied" in normalized_error:
            if "iam" in cleaned_line.lower():
                return cleaned_line

        if "quota" in normalized_error and "quota" in cleaned_line.lower():
            return cleaned_line

    return ""


def is_similar_step(existing_step: str, new_step: str) -> bool:
    """Return True when two steps are exact or near duplicates."""
    if existing_step == new_step:
        return True

    existing_lower = existing_step.lower()
    new_lower = new_step.lower()
    if existing_lower in new_lower or new_lower in existing_lower:
        return True

    prefix_length = min(25, len(existing_lower), len(new_lower))
    if prefix_length > 0:
        return existing_lower[:prefix_length] == new_lower[:prefix_length]

    return False


def merge_unique_steps(primary_steps: list, secondary_steps: list) -> list:
    """Merge two step lists while avoiding exact and near duplicates."""
    merged_steps = []

    for step in primary_steps + secondary_steps:
        normalized_step = step.strip()
        if not normalized_step:
            continue

        if any(is_similar_step(existing, normalized_step) for existing in merged_steps):
            continue

        merged_steps.append(normalized_step)

    return merged_steps


def build_rerun_guidance(dag_id: str, task_id: str) -> str:
    """Build standard Airflow rerun guidance for support engineers."""
    return (
        f"After applying the fix, clear the failed task '{task_id}' in DAG "
        f"'{dag_id}' and rerun from that task onward. Monitor downstream tasks."
    )


def build_support_summary(
    dag_id: str,
    task_id: str,
    probable_root_cause: str,
    confidence: str,
    recommended_steps: list,
    owner_team: str,
    priority: str,
) -> str:
    """Build a concise support-team-ready incident summary."""
    step_preview = "; ".join(recommended_steps[:3])
    return (
        f"Incident on DAG '{dag_id}', failed task '{task_id}'. "
        f"Probable root cause ({confidence} confidence): {probable_root_cause} "
        f"Owner team: {owner_team} (priority {priority}). "
        f"Recommended actions: {step_preview}."
    )


def build_resolution_plan(
    resolution_context: dict,
    mode: str = "dry_run",
) -> dict:
    """
    Build an actionable resolution plan from root cause and guidance sources.

    Dry-run mode uses deterministic rules only (no LLM required).
    """
    dag_id = resolution_context.get("dag_id", "")
    task_id = resolution_context.get("task_id", "")
    error_message = resolution_context.get("error_message", "")
    evidence = resolution_context.get("evidence", {})
    root_cause_analysis = resolution_context.get("root_cause_analysis", {})

    runbook_sections = evidence.get("runbook", {}).get("sections", {})
    runbook_mapping = evidence.get("runbook", {}).get("mapping", {})
    kb_result = evidence.get("knowledge_base", {})

    top_resolution = None
    resolution_examples = kb_result.get("resolution_examples", [])
    if resolution_examples:
        top_resolution = resolution_examples[0]

    runbook_resolution_text = extract_runbook_resolution_section(
        runbook_sections,
        task_id,
    )
    runbook_steps = parse_numbered_steps(runbook_resolution_text)

    kb_steps = []
    validation_steps = []
    escalation_hint = ""
    if top_resolution is not None:
        kb_steps = parse_numbered_steps(top_resolution.get("resolution_steps", ""))
        validation_steps = parse_numbered_steps(
            top_resolution.get("validation_steps", "")
        )
        escalation_hint = top_resolution.get("escalation_hint", "")

    recommended_steps = merge_unique_steps(runbook_steps, kb_steps)

    runbook_escalation = extract_runbook_escalation_hint(
        runbook_sections,
        error_message,
    )
    if runbook_escalation and not escalation_hint:
        escalation_hint = runbook_escalation

    recovery_section = runbook_sections.get("Recovery Procedures", "")
    recovery_steps = parse_numbered_steps(recovery_section)

    probable_root_cause = root_cause_analysis.get(
        "probable_root_cause",
        "Root cause not determined.",
    )
    confidence = root_cause_analysis.get("confidence", "low")
    owner_team = runbook_mapping.get("owner_team", "unknown")
    priority = runbook_mapping.get("priority", "unknown")
    rerun_guidance = build_rerun_guidance(dag_id=dag_id, task_id=task_id)

    support_summary = build_support_summary(
        dag_id=dag_id,
        task_id=task_id,
        probable_root_cause=probable_root_cause,
        confidence=confidence,
        recommended_steps=recommended_steps,
        owner_team=owner_team,
        priority=priority,
    )

    rag_hint = ""
    evidence = resolution_context.get("evidence", {})
    rag_retrieval = evidence.get("rag_retrieval")
    if rag_retrieval:
        for match in rag_retrieval.get("matches", []):
            if match.get("source_type") == "runbook":
                rag_hint = (
                    f"RAG matched runbook section '{match.get('section_title')}' "
                    f"from document '{match.get('document_id')}'."
                )
                break

    return {
        "agent": "resolution_agent",
        "mode": mode,
        "summary": support_summary,
        "dag_id": dag_id,
        "task_id": task_id,
        "error_message": error_message,
        "probable_root_cause": probable_root_cause,
        "confidence": confidence,
        "owner_team": owner_team,
        "priority": priority,
        "recommended_steps": recommended_steps,
        "validation_steps": validation_steps,
        "recovery_steps": recovery_steps,
        "escalation_hint": escalation_hint,
        "rerun_guidance": rerun_guidance,
        "knowledge_base_resolution_title": (
            top_resolution.get("title", "") if top_resolution else ""
        ),
        "runbook_resolution_source": "Resolution Steps",
        "support_summary": support_summary,
        "rag_hint": rag_hint,
        "rag_enabled": evidence.get("rag_enabled", False),
        "status": "completed",
    }
