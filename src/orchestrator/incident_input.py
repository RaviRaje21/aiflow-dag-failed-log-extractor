"""Functions for validating Airflow incident inputs from ITSM tickets."""

from src.logging_setup import get_logger

logger = get_logger("orchestrator.input")


def normalize_text(value: str) -> str:
    """Remove leading and trailing whitespace from a text field."""
    return value.strip()


def validate_incident_input(dag_id: str, task_id: str, error_message: str) -> dict:
    """
    Validate and normalize the three fields we receive when a DAG fails.

    In production, these values come from your existing log extraction process.
    For learning, we pass them manually or from a test script.

    Args:
        dag_id: The Airflow DAG identifier (for example, customer_sales_pipeline).
        task_id: The task that failed inside the DAG.
        error_message: The error text captured from Airflow logs.

    Returns:
        A dictionary with normalized dag_id, task_id, and error_message.

    Raises:
        ValueError: If any required field is empty after normalization.
    """
    normalized_dag_id = normalize_text(dag_id)
    normalized_task_id = normalize_text(task_id)
    normalized_error_message = normalize_text(error_message)

    missing_fields = []
    if not normalized_dag_id:
        missing_fields.append("dag_id")
    if not normalized_task_id:
        missing_fields.append("task_id")
    if not normalized_error_message:
        missing_fields.append("error_message")

    if missing_fields:
        joined_fields = ", ".join(missing_fields)
        logger.warning("Incident validation failed. Missing fields: %s", joined_fields)
        raise ValueError(f"Missing required incident fields: {joined_fields}")

    logger.info(
        "Incident input validated. dag_id=%s task_id=%s",
        normalized_dag_id,
        normalized_task_id,
    )

    return {
        "dag_id": normalized_dag_id,
        "task_id": normalized_task_id,
        "error_message": normalized_error_message,
    }
