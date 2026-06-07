"""Hybrid analysis combining SQLite KB search and RAG retrieval."""

from src.agents.knowledge_base_agent.analysis import build_knowledge_base_analysis


def build_rag_match_summary(rag_result: dict) -> str:
    """Build a short summary from RAG retrieval output."""
    if not rag_result:
        return "RAG retrieval was not run."

    analysis = rag_result.get("analysis", {})
    return analysis.get("summary", "No RAG summary available.")


def build_top_rag_matches(rag_result: dict, max_matches: int = 3) -> list:
    """Return a compact list of top RAG matches for agent output."""
    matches = rag_result.get("matches", [])
    top_matches = []

    for match in matches[:max_matches]:
        top_matches.append(
            {
                "chunk_id": match.get("chunk_id"),
                "source_type": match.get("source_type"),
                "document_id": match.get("document_id"),
                "section_title": match.get("section_title"),
                "final_score": match.get("final_score", match.get("similarity_score")),
                "text_preview": match.get("text_preview", ""),
            }
        )

    return top_matches


def build_hybrid_knowledge_analysis(
    sqlite_analysis: dict,
    rag_result: dict | None,
    mode: str = "dry_run",
) -> dict:
    """
    Combine SQLite keyword search and vector RAG retrieval analysis.

    SQLite remains the primary structured source. RAG adds semantic context
    from runbooks, DAG code, and knowledge articles.
    """
    rag_enabled = rag_result is not None
    rag_summary = build_rag_match_summary(rag_result) if rag_enabled else ""
    top_rag_matches = build_top_rag_matches(rag_result) if rag_enabled else []

    summary_parts = [sqlite_analysis.get("summary", "")]
    if rag_enabled:
        summary_parts.append(rag_summary)

    return {
        "agent": "knowledge_base_agent",
        "mode": mode,
        "summary": " ".join(part for part in summary_parts if part),
        "sqlite_analysis": sqlite_analysis,
        "rag_enabled": rag_enabled,
        "rag_analysis": rag_result.get("analysis", {}) if rag_enabled else {},
        "top_rag_matches": top_rag_matches,
        "rag_match_count": rag_result.get("match_count", 0) if rag_enabled else 0,
        "status": "completed",
    }
