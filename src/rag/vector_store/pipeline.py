"""Main vector store build and search pipeline."""

from src.logging_setup import get_logger
from src.rag.embeddings.api_embedder import embed_text_batch_with_api
from src.rag.embeddings.dry_run_embedder import build_dry_run_embedding
from src.rag.vector_store.connection import get_vector_store_path
from src.rag.vector_store.connection import open_vector_store
from src.rag.vector_store.loader import clear_vector_records
from src.rag.vector_store.loader import create_schema
from src.rag.vector_store.loader import fetch_all_vector_records
from src.rag.vector_store.loader import fetch_vector_records_by_source_type
from src.rag.vector_store.loader import insert_vector_record
from src.rag.vector_store.loader import load_vector_records_from_embeddings
from src.rag.vector_store.similarity import rank_vectors_by_similarity

logger = get_logger("rag.vector_store.pipeline")

ALLOWED_VECTOR_SOURCE_TYPES = {
    "",
    "runbook",
    "dag",
    "knowledge_base",
}


def validate_vector_source_type(source_type: str) -> str:
    """Validate optional source_type filter for vector search."""
    normalized_source_type = source_type.strip().lower()
    if normalized_source_type not in ALLOWED_VECTOR_SOURCE_TYPES:
        allowed_values = ", ".join(
            sorted(value for value in ALLOWED_VECTOR_SOURCE_TYPES if value)
        )
        raise ValueError(
            f"Invalid source_type '{source_type}'. "
            f"Allowed values: {allowed_values} or omit for all."
        )
    return normalized_source_type


def get_vector_store_stats(settings: dict) -> dict:
    """Return table counts and metadata from the vector store."""
    db_path = get_vector_store_path(settings)
    connection = open_vector_store(db_path)

    try:
        create_schema(connection)
        total_count = connection.execute(
            "SELECT COUNT(*) AS count_value FROM vector_records;"
        ).fetchone()["count_value"]

        source_rows = connection.execute(
            """
            SELECT source_type, COUNT(*) AS count_value
            FROM vector_records
            GROUP BY source_type
            ORDER BY source_type;
            """
        ).fetchall()

        dimension_row = connection.execute(
            """
            SELECT embedding_dimensions, embedding_mode, embedding_model
            FROM vector_records
            ORDER BY id
            LIMIT 1;
            """
        ).fetchone()
    finally:
        connection.close()

    source_type_counts = {
        row["source_type"]: row["count_value"] for row in source_rows
    }

    return {
        "vector_store_path": db_path,
        "record_count": total_count,
        "source_type_counts": source_type_counts,
        "embedding_mode": dimension_row["embedding_mode"] if dimension_row else "",
        "embedding_model": dimension_row["embedding_model"] if dimension_row else "",
        "embedding_dimensions": (
            dimension_row["embedding_dimensions"] if dimension_row else 0
        ),
        "status": "ok",
    }


def build_vector_store(settings: dict, force_reload: bool = False) -> dict:
    """
    Load Step 16 embeddings into the local SQLite vector store.

    Args:
        settings: Application settings.
        force_reload: When True, clear existing records before reload.

    Returns:
        Build summary dictionary.
    """
    embedding_records = load_vector_records_from_embeddings(settings)
    if not embedding_records:
        raise ValueError(
            "No embedding records found. Run --embed-documents first."
        )

    db_path = get_vector_store_path(settings)
    connection = open_vector_store(db_path)

    try:
        create_schema(connection)

        if force_reload:
            clear_vector_records(connection)

        inserted_count = 0
        for record in embedding_records:
            insert_vector_record(connection, record)
            inserted_count += 1

        connection.commit()
    finally:
        connection.close()

    logger.info(
        "Vector store build completed. path=%s records=%d",
        db_path,
        inserted_count,
    )

    return {
        "phase": "step_17_vector_store",
        "vector_store_path": db_path,
        "inserted_count": inserted_count,
        "force_reload": force_reload,
        "embedding_mode": embedding_records[0].get("embedding_mode", ""),
        "embedding_model": embedding_records[0].get("embedding_model", ""),
        "embedding_dimensions": embedding_records[0].get("embedding_dimensions", 0),
        "status": "completed",
    }


def build_query_embedding(
    query_text: str,
    settings: dict,
    stored_records: list,
    use_api: bool,
) -> list:
    """Create an embedding vector for a search query."""
    normalized_query = query_text.strip()
    if not normalized_query:
        raise ValueError("Search query cannot be empty.")

    if not stored_records:
        raise ValueError("Vector store has no records to search.")

    if use_api:
        vectors = embed_text_batch_with_api(texts=[normalized_query], settings=settings)
        return vectors[0]

    dimensions = stored_records[0]["embedding_dimensions"]
    return build_dry_run_embedding(
        text=normalized_query,
        dimensions=dimensions,
    )


def search_vector_store(
    settings: dict,
    query_text: str,
    limit: int,
    source_type: str = "",
    use_api: bool = False,
) -> dict:
    """
    Search the vector store using cosine similarity.

    Args:
        settings: Application settings.
        query_text: Natural-language query text.
        limit: Maximum number of matches to return.
        source_type: Optional filter: runbook, dag, knowledge_base.
        use_api: When True, embed query with Google GenAI API.

    Returns:
        Search result dictionary with ranked matches.
    """
    normalized_source_type = validate_vector_source_type(source_type)
    db_path = get_vector_store_path(settings)
    connection = open_vector_store(db_path)

    try:
        create_schema(connection)
        if normalized_source_type:
            stored_records = fetch_vector_records_by_source_type(
                connection,
                normalized_source_type,
            )
        else:
            stored_records = fetch_all_vector_records(connection)
    finally:
        connection.close()

    if not stored_records:
        raise ValueError(
            "Vector store is empty. Run --build-vector-store first."
        )

    query_vector = build_query_embedding(
        query_text=query_text,
        settings=settings,
        stored_records=stored_records,
        use_api=use_api,
    )

    ranked_matches = rank_vectors_by_similarity(
        query_vector=query_vector,
        stored_records=stored_records,
        limit=limit,
    )

    for match in ranked_matches:
        match.pop("embedding", None)

    logger.info(
        "Vector search completed. query=%s matches=%d",
        query_text,
        len(ranked_matches),
    )

    return {
        "phase": "step_17_vector_search",
        "query": query_text,
        "source_type_filter": normalized_source_type or "all",
        "embedding_mode": "api" if use_api else "dry_run",
        "match_count": len(ranked_matches),
        "matches": ranked_matches,
        "vector_store_path": db_path,
        "status": "completed",
    }
