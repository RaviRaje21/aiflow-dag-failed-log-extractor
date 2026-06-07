"""Deterministic analysis helpers for knowledge base search results."""

ERROR_SIGNATURE_KEYWORDS = [
    "403 Access Denied",
    "Access Denied",
    "Exceeded rate limits",
    "null percentage above threshold",
    "ExternalTaskSensor timed out",
    "Connection timed out",
    "scheduler heartbeat unavailable",
    "Task timed out",
]


def build_knowledge_search_query(
    error_message: str,
    dag_id: str = "",
    task_id: str = "",
) -> str:
    """
    Build a search query from incident context.

    We prioritize recognizable error signatures because they map directly
    to incident_patterns.error_signature in the knowledge base.
    """
    normalized_error = error_message.strip()
    if not normalized_error:
        raise ValueError("error_message is required for knowledge base search.")

    for signature in ERROR_SIGNATURE_KEYWORDS:
        if signature.lower() in normalized_error.lower():
            return signature

    if task_id.strip():
        return f"{normalized_error} {task_id.strip()}"

    if dag_id.strip():
        return f"{normalized_error} {dag_id.strip()}"

    return normalized_error


def pick_top_incident_pattern(incident_patterns: list) -> dict | None:
    """Return the highest-priority incident pattern from search results."""
    if not incident_patterns:
        return None
    return incident_patterns[0]


def pick_top_resolution_example(resolution_examples: list) -> dict | None:
    """Return the first resolution example from search results."""
    if not resolution_examples:
        return None
    return resolution_examples[0]


def build_pattern_summary(incident_pattern: dict | None) -> str:
    """Build a short summary from a matched incident pattern."""
    if incident_pattern is None:
        return "No matching incident pattern found in knowledge base."

    return (
        f"Matched pattern '{incident_pattern['pattern_name']}' "
        f"({incident_pattern['category']}, severity={incident_pattern['severity']}). "
        f"Typical root cause: {incident_pattern['typical_root_cause']}"
    )


def build_resolution_hint(resolution_example: dict | None) -> str:
    """Build a short resolution hint from a matched example."""
    if resolution_example is None:
        return "No resolution example found. Review knowledge articles manually."

    return (
        f"Knowledge base example '{resolution_example['title']}' "
        f"for pattern '{resolution_example['pattern_name']}'. "
        "Review resolution_steps and validation_steps."
    )


def build_knowledge_base_analysis(
    search_result: dict,
    error_message: str,
    dag_id: str = "",
    task_id: str = "",
    mode: str = "dry_run",
) -> dict:
    """
    Build support-team-oriented analysis from knowledge base search output.

    Dry-run mode uses deterministic rules only (no LLM required).
    """
    incident_patterns = search_result.get("incident_patterns", [])
    resolution_examples = search_result.get("resolution_examples", [])
    knowledge_articles = search_result.get("knowledge_articles", [])

    top_pattern = pick_top_incident_pattern(incident_patterns)
    top_resolution = pick_top_resolution_example(resolution_examples)
    pattern_summary = build_pattern_summary(top_pattern)
    resolution_hint = build_resolution_hint(top_resolution)

    summary_parts = [
        f"Knowledge base search for query '{search_result.get('query', '')}'.",
        f"Total matches: {search_result.get('total_matches', 0)}.",
        pattern_summary,
    ]

    if top_resolution is not None:
        summary_parts.append(
            f"Top resolution example: {top_resolution['title']}."
        )

    if knowledge_articles:
        article_titles = ", ".join(article["title"] for article in knowledge_articles[:3])
        summary_parts.append(f"Related articles: {article_titles}.")

    return {
        "agent": "knowledge_base_agent",
        "mode": mode,
        "summary": " ".join(summary_parts),
        "search_query": search_result.get("query", ""),
        "error_message": error_message,
        "dag_id": dag_id,
        "task_id": task_id,
        "total_matches": search_result.get("total_matches", 0),
        "top_incident_pattern": top_pattern,
        "top_resolution_example": top_resolution,
        "incident_pattern_count": len(incident_patterns),
        "resolution_example_count": len(resolution_examples),
        "knowledge_article_count": len(knowledge_articles),
        "pattern_summary": pattern_summary,
        "resolution_hint": resolution_hint,
        "status": "completed",
    }
