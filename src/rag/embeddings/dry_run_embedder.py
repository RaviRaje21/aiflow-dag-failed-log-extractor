"""Deterministic dry-run embeddings for local learning without an API key."""

import hashlib


def build_dry_run_embedding(text: str, dimensions: int) -> list:
    """
    Build a deterministic pseudo-embedding from text.

    The same input text always returns the same vector. This is useful for
    learning and testing the RAG pipeline before connecting to a real model.
    """
    if dimensions <= 0:
        raise ValueError("dimensions must be greater than 0.")

    normalized_text = text.strip()
    if not normalized_text:
        raise ValueError("Cannot build embedding for empty text.")

    values = []
    for index in range(dimensions):
        digest = hashlib.sha256(
            f"{normalized_text}:{index}".encode("utf-8")
        ).hexdigest()
        numeric = int(digest[:8], 16)
        normalized_value = (numeric / 0xFFFFFFFF) * 2 - 1
        values.append(round(normalized_value, 6))

    return values
