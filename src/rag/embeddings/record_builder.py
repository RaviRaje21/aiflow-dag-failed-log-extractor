"""Build embedding records linked to document chunks."""

def build_text_preview(text: str, preview_length: int = 120) -> str:
    """Create a short preview of chunk text for embedding records."""
    normalized_text = text.strip().replace("\n", " ")
    if len(normalized_text) <= preview_length:
        return normalized_text
    return normalized_text[: preview_length - 3] + "..."


def build_embedding_record(
    chunk: dict,
    embedding_vector: list,
    embedding_mode: str,
    embedding_model: str,
) -> dict:
    """Attach one embedding vector to its source chunk metadata."""
    return {
        "chunk_id": chunk["chunk_id"],
        "document_id": chunk["document_id"],
        "source_type": chunk["source_type"],
        "section_title": chunk.get("section_title", ""),
        "text_preview": build_text_preview(chunk.get("text", "")),
        "char_count": chunk.get("char_count", 0),
        "embedding": embedding_vector,
        "embedding_mode": embedding_mode,
        "embedding_model": embedding_model,
        "embedding_dimensions": len(embedding_vector),
        "metadata": dict(chunk.get("metadata", {})),
    }
