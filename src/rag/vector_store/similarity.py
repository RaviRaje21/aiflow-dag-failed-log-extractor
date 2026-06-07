"""Vector similarity helpers for local semantic search."""

import math


def cosine_similarity(vector_a: list, vector_b: list) -> float:
    """
    Compute cosine similarity between two vectors.

    Returns:
        Similarity score between -1.0 and 1.0. Higher means more similar.
    """
    if len(vector_a) != len(vector_b):
        raise ValueError("Vectors must have the same number of dimensions.")

    dot_product = 0.0
    magnitude_a = 0.0
    magnitude_b = 0.0

    for value_a, value_b in zip(vector_a, vector_b):
        dot_product += value_a * value_b
        magnitude_a += value_a * value_a
        magnitude_b += value_b * value_b

    if magnitude_a == 0 or magnitude_b == 0:
        return 0.0

    return dot_product / (math.sqrt(magnitude_a) * math.sqrt(magnitude_b))


def rank_vectors_by_similarity(
    query_vector: list,
    stored_records: list,
    limit: int,
) -> list:
    """
    Rank stored vector records by cosine similarity to a query vector.

    Args:
        query_vector: Query embedding vector.
        stored_records: Records loaded from the vector store.
        limit: Maximum number of ranked results to return.

    Returns:
        Ranked list of records with similarity_score added.
    """
    ranked_records = []

    for record in stored_records:
        similarity_score = cosine_similarity(
            vector_a=query_vector,
            vector_b=record["embedding"],
        )
        ranked_record = dict(record)
        ranked_record["similarity_score"] = round(similarity_score, 6)
        ranked_records.append(ranked_record)

    ranked_records.sort(
        key=lambda item: item["similarity_score"],
        reverse=True,
    )
    return ranked_records[:limit]
