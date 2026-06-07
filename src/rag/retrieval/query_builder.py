"""Build retrieval queries from incident context."""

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


def extract_error_signature(error_message: str) -> str:
    """Extract a recognizable error signature from a long error message."""
    normalized_error = error_message.strip()
    for signature in ERROR_SIGNATURE_KEYWORDS:
        if signature.lower() in normalized_error.lower():
            return signature
    return normalized_error


def build_retrieval_query(
    error_message: str,
    dag_id: str = "",
    task_id: str = "",
) -> str:
    """
    Build a retrieval query from incident fields.

    The query combines the error signature with DAG and task context so
    vector search can surface the most relevant runbook, DAG, and KB chunks.
    """
    normalized_error = error_message.strip()
    if not normalized_error:
        raise ValueError("error_message is required for retrieval.")

    signature = extract_error_signature(normalized_error)
    query_parts = [signature]

    if task_id.strip():
        query_parts.append(f"failed task {task_id.strip()}")

    if dag_id.strip():
        query_parts.append(f"dag {dag_id.strip()}")

    return " ".join(query_parts)


def build_retrieval_filters(
    dag_id: str = "",
    task_id: str = "",
    source_type: str = "",
) -> dict:
    """Build filter metadata used during retrieval post-processing."""
    return {
        "dag_id": dag_id.strip(),
        "task_id": task_id.strip(),
        "source_type": source_type.strip().lower(),
    }
