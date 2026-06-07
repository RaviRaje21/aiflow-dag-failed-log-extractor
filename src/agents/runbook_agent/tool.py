"""ADK tool function for retrieving DAG runbooks."""

from src.config.settings import load_settings
from src.logging_setup import get_logger
from src.runbooks.lookup import lookup_runbook_by_dag_id

logger = get_logger("agents.runbook.tool")


def get_runbook(dag_id: str) -> dict:
    """
    Retrieve the operational runbook associated with a DAG ID.

    This function is registered as an ADK tool. The LLM agent calls it with
    dag_id to load runbook sections such as failure scenarios, resolution
    steps, and escalation guidance.

    Args:
        dag_id: Airflow DAG identifier (for example, customer_sales_pipeline).

    Returns:
        Structured runbook data with mapping metadata and parsed sections.
    """
    settings = load_settings()
    result = lookup_runbook_by_dag_id(
        settings=settings,
        dag_id=dag_id,
        include_full_content=False,
    )

    logger.info("ADK tool get_runbook completed. dag_id=%s", dag_id)
    return result
