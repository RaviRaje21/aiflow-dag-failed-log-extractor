"""Format retrieval results for support teams and downstream agents."""

SOURCE_TYPE_LABELS = {
    "runbook": "Runbook Guidance",
    "dag": "DAG Source Context",
    "knowledge_base": "Knowledge Base Article",
}


def calculate_relevance_boost(match: dict, filters: dict) -> float:
    """
    Apply a small score boost when match metadata aligns with the incident.

    This is a simple post-ranking step used before final sorting.
    """
    boost = 0.0
    metadata = match.get("metadata", {})
    dag_id = filters.get("dag_id", "")
    task_id = filters.get("task_id", "")

    if dag_id and metadata.get("dag_id") == dag_id:
        boost += 0.05

    searchable_text = " ".join(
        [
            match.get("section_title", ""),
            match.get("text_preview", ""),
            match.get("full_text", ""),
        ]
    ).lower()

    if task_id and task_id.lower() in searchable_text:
        boost += 0.03

    return boost


def apply_incident_ranking(matches: list, filters: dict) -> list:
    """Re-rank matches using vector score plus simple incident-aware boosts."""
    reranked_matches = []

    for match in matches:
        reranked_match = dict(match)
        base_score = reranked_match.get("similarity_score", 0.0)
        boost = calculate_relevance_boost(reranked_match, filters)
        reranked_match["relevance_boost"] = round(boost, 6)
        reranked_match["final_score"] = round(base_score + boost, 6)
        reranked_matches.append(reranked_match)

    reranked_matches.sort(key=lambda item: item["final_score"], reverse=True)
    return reranked_matches


def filter_matches_by_dag_id(matches: list, dag_id: str) -> list:
    """Keep only matches tied to the incident DAG when dag_id is provided."""
    if not dag_id.strip():
        return matches

    filtered_matches = []
    for match in matches:
        metadata = match.get("metadata", {})
        document_id = match.get("document_id", "")
        if metadata.get("dag_id") == dag_id or document_id == dag_id:
            filtered_matches.append(match)

    return filtered_matches if filtered_matches else matches


def group_matches_by_source_type(matches: list) -> dict:
    """Group retrieval matches by source_type."""
    grouped_results = {
        "runbook": [],
        "dag": [],
        "knowledge_base": [],
    }

    for match in matches:
        source_type = match.get("source_type", "")
        if source_type in grouped_results:
            grouped_results[source_type].append(match)

    return grouped_results


def build_relevance_hint(match: dict) -> str:
    """Build a short hint explaining why a match may be useful."""
    source_type = match.get("source_type", "")
    section_title = match.get("section_title", "")
    label = SOURCE_TYPE_LABELS.get(source_type, "Document")

    if section_title:
        return f"{label} section '{section_title}' may contain relevant guidance."

    return f"{label} content may contain relevant guidance."


def build_retrieval_summary(
    query: str,
    matches: list,
    filters: dict,
) -> str:
    """Build a concise retrieval summary for support engineers."""
    if not matches:
        return (
            f"No retrieval matches found for query '{query}'. "
            "Consider rebuilding chunks, embeddings, and the vector store."
        )

    top_match = matches[0]
    source_type = top_match.get("source_type", "unknown")
    section_title = top_match.get("section_title", "unknown")
    dag_id = filters.get("dag_id", "")

    summary_parts = [
        f"Retrieval query '{query}' returned {len(matches)} matches.",
        f"Top match: {source_type} section '{section_title}' "
        f"(score={top_match.get('final_score', top_match.get('similarity_score', 0))}).",
    ]

    if dag_id:
        summary_parts.append(f"Incident DAG filter context: {dag_id}.")

    return " ".join(summary_parts)


def build_retrieval_analysis(
    query: str,
    matches: list,
    filters: dict,
    mode: str = "dry_run",
) -> dict:
    """Build structured retrieval analysis from ranked matches."""
    grouped_results = group_matches_by_source_type(matches)
    top_matches = []

    for match in matches[:3]:
        top_match = {
            "chunk_id": match.get("chunk_id"),
            "source_type": match.get("source_type"),
            "document_id": match.get("document_id"),
            "section_title": match.get("section_title"),
            "similarity_score": match.get("similarity_score"),
            "final_score": match.get("final_score"),
            "relevance_hint": build_relevance_hint(match),
            "text_preview": match.get("text_preview", ""),
        }
        top_matches.append(top_match)

    return {
        "phase": "step_18_retrieval",
        "mode": mode,
        "summary": build_retrieval_summary(query, matches, filters),
        "query": query,
        "filters": filters,
        "match_count": len(matches),
        "top_matches": top_matches,
        "results_by_source": {
            "runbook_count": len(grouped_results["runbook"]),
            "dag_count": len(grouped_results["dag"]),
            "knowledge_base_count": len(grouped_results["knowledge_base"]),
        },
        "status": "completed",
    }
