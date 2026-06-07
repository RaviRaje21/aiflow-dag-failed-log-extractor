"""Deterministic analysis helpers for DAG context (dry-run mode)."""


def find_task_group_for_task(task_groups: list, focused_snippet: str, task_id: str) -> str:
    """
    Find the task group that contains the focused task.

    We walk backward from the task_id line and return the nearest group_id above it.
    """
    lines = focused_snippet.splitlines()
    task_line_index = None

    for index, line in enumerate(lines):
        if f'task_id="{task_id}"' in line or f"task_id='{task_id}'" in line:
            task_line_index = index
            break

    if task_line_index is None:
        return ""

    for index in range(task_line_index, -1, -1):
        line = lines[index]
        for group_name in task_groups:
            marker = f'group_id="{group_name}"'
            if marker in line:
                return group_name

    return ""


def build_failed_task_analysis(context: dict) -> dict:
    """Build analysis details for the failed task when available."""
    focused_task = context.get("focused_task")
    if not focused_task or not focused_task.get("found"):
        return {
            "found": False,
            "message": "Failed task snippet was not found in DAG source.",
        }

    snippet = focused_task.get("snippet", "")
    task_groups = context.get("task_groups", [])
    task_id = focused_task.get("task_id", "")
    task_group = find_task_group_for_task(task_groups, snippet, task_id)

    return {
        "found": True,
        "task_id": focused_task.get("task_id"),
        "task_group": task_group or "unknown",
        "match_line": focused_task.get("match_line"),
        "snippet_preview": snippet[:500],
    }


def build_dag_context_analysis(dag_context_result: dict, mode: str = "dry_run") -> dict:
    """
    Build a human-readable analysis from raw DAG context tool output.

    Dry-run mode uses deterministic rules only (no LLM required).
    """
    context = dag_context_result.get("context", {})
    metadata = context.get("metadata", {})
    failed_task_analysis = build_failed_task_analysis(context)

    summary_parts = [
        f"DAG '{metadata.get('dag_id', dag_context_result.get('dag_id', ''))}'",
        f"has {context.get('task_count', 0)} tasks",
        f"and runs on schedule '{metadata.get('schedule', 'unknown')}'.",
    ]

    if metadata.get("description"):
        summary_parts.append(f"Purpose: {metadata['description']}")

    if failed_task_analysis.get("found"):
        summary_parts.append(
            "Failed task "
            f"'{failed_task_analysis['task_id']}' appears in task group "
            f"'{failed_task_analysis['task_group']}'."
        )

    return {
        "agent": "dag_context_agent",
        "mode": mode,
        "summary": " ".join(summary_parts),
        "dag_metadata": metadata,
        "task_groups": context.get("task_groups", []),
        "task_ids": context.get("task_ids", []),
        "dependency_count": len(context.get("dependencies", [])),
        "failed_task_analysis": failed_task_analysis,
        "status": "completed",
    }
