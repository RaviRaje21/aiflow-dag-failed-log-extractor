"""Functions for extracting context from DAG Python source code."""

import re

TASK_ID_PATTERN = re.compile(r"""task_id\s*=\s*["']([^"']+)["']""")
TASK_GROUP_PATTERN = re.compile(r"""group_id\s*=\s*["']([^"']+)["']""")
DAG_ID_PATTERN = re.compile(r"""dag_id\s*=\s*["']([^"']+)["']""")
DESCRIPTION_PATTERN = re.compile(r"""description\s*=\s*["']([^"']+)["']""")
SCHEDULE_PATTERN = re.compile(r"""schedule\s*=\s*["']([^"']+)["']""")
TAG_PATTERN = re.compile(r"""tags\s*=\s*\[([^\]]*)\]""")
DEPENDENCY_PATTERN = re.compile(r"""^(\s*)([A-Za-z0-9_.\[\]'\"]+)\s*>>\s*([A-Za-z0-9_.\[\]'\"]+)""")


def find_first_match(pattern: re.Pattern, source_code: str, default: str = "") -> str:
    """Return the first regex match group or a default value."""
    match = pattern.search(source_code)
    if match is None:
        return default
    return match.group(1).strip()


def extract_task_ids(source_code: str) -> list:
    """Extract all task_id values from DAG source code."""
    task_ids = TASK_ID_PATTERN.findall(source_code)
    # Preserve order while removing duplicates.
    seen = set()
    ordered_task_ids = []
    for task_id in task_ids:
        if task_id not in seen:
            seen.add(task_id)
            ordered_task_ids.append(task_id)
    return ordered_task_ids


def extract_task_groups(source_code: str) -> list:
    """Extract TaskGroup group_id values from DAG source code."""
    return TASK_GROUP_PATTERN.findall(source_code)


def extract_tags(source_code: str) -> list:
    """Extract DAG tags from a tags=[...] list."""
    tags_text = find_first_match(TAG_PATTERN, source_code, default="")
    if not tags_text:
        return []

    tag_matches = re.findall(r"""["']([^"']+)["']""", tags_text)
    return tag_matches


def extract_dependencies(source_code: str) -> list:
    """
    Extract simple task dependency lines that use the >> operator.

    Returns:
        List of dictionaries with upstream and downstream text snippets.
    """
    dependencies = []
    for line in source_code.splitlines():
        match = DEPENDENCY_PATTERN.search(line)
        if match is None:
            continue

        dependencies.append(
            {
                "upstream": match.group(2).strip(),
                "downstream": match.group(3).strip(),
                "expression": line.strip(),
            }
        )
    return dependencies


def extract_dag_metadata(source_code: str) -> dict:
    """Extract high-level DAG metadata from source code."""
    return {
        "dag_id": find_first_match(DAG_ID_PATTERN, source_code),
        "description": find_first_match(DESCRIPTION_PATTERN, source_code),
        "schedule": find_first_match(SCHEDULE_PATTERN, source_code),
        "tags": extract_tags(source_code),
    }


def extract_task_snippet(
    source_code: str,
    task_id: str,
    context_lines: int = 20,
) -> dict:
    """
    Extract source lines around a specific task definition.

    Args:
        source_code: Full DAG Python source.
        task_id: Failed task identifier.
        context_lines: Number of lines before and after the match.

    Returns:
        Dictionary with line numbers and snippet text.
    """
    lines = source_code.splitlines()
    needle = f'task_id="{task_id}"'
    alternate_needle = f"task_id='{task_id}'"

    match_line_number = None
    for index, line in enumerate(lines):
        if needle in line or alternate_needle in line:
            match_line_number = index + 1
            break

    if match_line_number is None:
        return {
            "task_id": task_id,
            "found": False,
            "snippet": "",
            "start_line": None,
            "end_line": None,
            "match_line": None,
        }

    start_index = max(0, match_line_number - 1 - context_lines)
    end_index = min(len(lines), match_line_number + context_lines)
    snippet_lines = lines[start_index:end_index]

    return {
        "task_id": task_id,
        "found": True,
        "snippet": "\n".join(snippet_lines),
        "start_line": start_index + 1,
        "end_line": end_index,
        "match_line": match_line_number,
    }


def extract_dag_context_from_source(
    source_code: str,
    task_id: str = "",
    context_lines: int = 20,
) -> dict:
    """
    Build a structured context dictionary from DAG source code.

    Args:
        source_code: Full DAG Python source.
        task_id: Optional failed task to focus on.
        context_lines: Lines of context around failed task.

    Returns:
        Structured DAG context dictionary.
    """
    metadata = extract_dag_metadata(source_code)
    task_ids = extract_task_ids(source_code)
    task_groups = extract_task_groups(source_code)
    dependencies = extract_dependencies(source_code)

    context = {
        "metadata": metadata,
        "task_groups": task_groups,
        "task_ids": task_ids,
        "task_count": len(task_ids),
        "dependencies": dependencies,
        "source_length": len(source_code),
    }

    if task_id.strip():
        context["focused_task"] = extract_task_snippet(
            source_code=source_code,
            task_id=task_id.strip(),
            context_lines=context_lines,
        )

    return context
