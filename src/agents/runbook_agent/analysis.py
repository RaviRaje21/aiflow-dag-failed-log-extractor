"""Deterministic analysis helpers for runbook content (dry-run mode)."""

KEY_RUNBOOK_SECTIONS = [
    "Business Purpose",
    "Common Failure Scenarios",
    "Root Cause Examples",
    "Resolution Steps",
    "Escalation Matrix",
    "Validation Checklist",
    "Recovery Procedures",
]


def extract_key_sections(sections: dict) -> dict:
    """Return the most operationally useful runbook sections."""
    key_sections = {}
    for section_name in KEY_RUNBOOK_SECTIONS:
        if section_name in sections:
            key_sections[section_name] = sections[section_name]
    return key_sections


def find_sections_mentioning_task(sections: dict, task_id: str) -> list:
    """
    Find runbook sections that mention the failed task_id.

    This helps support engineers quickly locate relevant guidance.
    """
    if not task_id.strip():
        return []

    matching_sections = []
    for section_name, section_text in sections.items():
        if task_id in section_text:
            matching_sections.append(section_name)

    return matching_sections


def build_resolution_hint(sections: dict, task_id: str) -> str:
    """
    Build a short resolution hint from the Resolution Steps section.

    If task_id appears in resolution steps, include a targeted note.
    """
    resolution_steps = sections.get("Resolution Steps", "")
    if not resolution_steps:
        return "No resolution steps section found in runbook."

    if task_id.strip() and task_id in resolution_steps:
        return (
            f"Runbook contains task-specific resolution guidance for '{task_id}'. "
            "Review the Resolution Steps section."
        )

    return "Review the Resolution Steps section for approved recovery actions."


def build_runbook_analysis(
    runbook_result: dict,
    task_id: str = "",
    mode: str = "dry_run",
) -> dict:
    """
    Build a support-team-oriented analysis from runbook tool output.

    Dry-run mode uses deterministic rules only (no LLM required).
    """
    sections = runbook_result.get("sections", {})
    mapping = runbook_result.get("mapping", {})
    key_sections = extract_key_sections(sections)
    task_sections = find_sections_mentioning_task(sections, task_id)
    resolution_hint = build_resolution_hint(sections, task_id)

    summary_parts = [
        f"Runbook found for DAG '{runbook_result.get('dag_id', '')}'.",
        f"Owner team: {mapping.get('owner_team', 'unknown')}.",
        f"Priority: {mapping.get('priority', 'unknown')}.",
    ]

    business_purpose = sections.get("Business Purpose", "")
    if business_purpose:
        summary_parts.append(f"Business purpose: {business_purpose}")

    if task_id.strip():
        if task_sections:
            joined_sections = ", ".join(task_sections)
            summary_parts.append(
                f"Failed task '{task_id}' is mentioned in sections: {joined_sections}."
            )
        else:
            summary_parts.append(
                f"Failed task '{task_id}' was not explicitly mentioned in runbook text."
            )

    return {
        "agent": "runbook_agent",
        "mode": mode,
        "summary": " ".join(summary_parts),
        "mapping": mapping,
        "key_sections": key_sections,
        "task_related_sections": task_sections,
        "resolution_hint": resolution_hint,
        "section_count": len(sections),
        "status": "completed",
    }
