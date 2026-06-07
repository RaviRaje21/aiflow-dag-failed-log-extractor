"""Text splitting helpers for RAG document chunking."""

import re


def slugify_text(value: str) -> str:
    """Convert text into a simple lowercase slug for chunk IDs."""
    lowered = value.lower().strip()
    slug = re.sub(r"[^a-z0-9]+", "_", lowered)
    return slug.strip("_") or "section"


def split_text_by_char_size(text: str, chunk_size: int, chunk_overlap: int) -> list:
    """
    Split long text into overlapping character-based chunks.

    This is a simple baseline splitter used when semantic sections are
    still too large for embedding models.
    """
    normalized_text = text.strip()
    if not normalized_text:
        return []

    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than 0.")

    if chunk_overlap < 0:
        raise ValueError("chunk_overlap cannot be negative.")

    if len(normalized_text) <= chunk_size:
        return [normalized_text]

    chunks = []
    start_index = 0
    text_length = len(normalized_text)

    while start_index < text_length:
        end_index = min(start_index + chunk_size, text_length)
        chunk_text = normalized_text[start_index:end_index].strip()
        if chunk_text:
            chunks.append(chunk_text)

        if end_index >= text_length:
            break

        next_start = end_index - chunk_overlap
        if next_start <= start_index:
            next_start = end_index
        start_index = next_start

    return chunks


def split_dag_source_into_blocks(source_text: str) -> list:
    """
    Split DAG Python source into logical blocks.

    Boundaries include function definitions and TaskGroup sections so chunks
    stay close to meaningful Airflow code units.
    """
    blocks = []
    current_lines = []

    for line in source_text.splitlines():
        is_boundary = (
            line.startswith("def ")
            or "with TaskGroup" in line
            or line.startswith("# Task Group")
        )

        if is_boundary and current_lines:
            block_text = "\n".join(current_lines).strip()
            if block_text:
                blocks.append(block_text)
            current_lines = []

        current_lines.append(line)

    if current_lines:
        block_text = "\n".join(current_lines).strip()
        if block_text:
            blocks.append(block_text)

    if not blocks:
        return [source_text.strip()]

    return blocks
