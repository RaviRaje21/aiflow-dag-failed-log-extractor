"""Enrich vector search matches with full chunk text."""

from src.rag.chunking.storage import load_document_chunks


def build_chunk_lookup(settings: dict) -> dict:
    """Build a chunk_id to chunk dictionary from saved chunk records."""
    chunk_result = load_document_chunks(settings)
    chunks = chunk_result.get("chunks", [])
    return {chunk["chunk_id"]: chunk for chunk in chunks}


def enrich_match_with_chunk_text(match: dict, chunk_lookup: dict) -> dict:
    """Attach full chunk text and extra metadata to one search match."""
    enriched_match = dict(match)
    chunk_id = match.get("chunk_id", "")
    chunk = chunk_lookup.get(chunk_id)

    if chunk is None:
        enriched_match["full_text"] = match.get("text_preview", "")
        enriched_match["chunk_found"] = False
        return enriched_match

    enriched_match["full_text"] = chunk.get("text", "")
    enriched_match["split_method"] = chunk.get("split_method", "")
    enriched_match["chunk_found"] = True
    return enriched_match


def enrich_retrieval_matches(settings: dict, matches: list) -> list:
    """Attach full chunk text to all vector search matches."""
    chunk_lookup = build_chunk_lookup(settings)
    return [
        enrich_match_with_chunk_text(match, chunk_lookup)
        for match in matches
    ]
