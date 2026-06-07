"""ADK tool function for retrieving DAG source context."""

from src.config.settings import load_settings
from src.dag_context.lookup import retrieve_dag_context
from src.logging_setup import get_logger

logger = get_logger("agents.dag_context.tool")


def get_dag_context(dag_id: str, task_id: str = "") -> dict:
    """
    Retrieve DAG source context for incident analysis.

    This function is registered as an ADK tool. The LLM agent calls it with
    dag_id and optional task_id. Settings are loaded inside the tool so the
    model only needs simple arguments.

    Args:
        dag_id: Airflow DAG identifier (for example, customer_sales_pipeline).
        task_id: Optional failed task identifier (for example, load_to_bigquery).

    Returns:
        Structured DAG context including metadata, tasks, groups, and snippets.
    """
    settings = load_settings()
    result = retrieve_dag_context(
        settings=settings,
        dag_id=dag_id,
        task_id=task_id,
        include_full_source=False,
        context_lines=20,
    )

    logger.info(
        "ADK tool get_dag_context completed. dag_id=%s task_id=%s",
        dag_id,
        task_id,
    )
    return result
