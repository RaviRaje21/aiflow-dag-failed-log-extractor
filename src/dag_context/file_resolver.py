"""Functions for locating DAG source files on disk."""

from pathlib import Path

from src.logging_setup import get_logger

logger = get_logger("dag_context.resolver")


def build_dag_file_name(dag_id: str) -> str:
    """
    Build the expected DAG file name from a DAG ID.

    Convention for this learning project:
        dag_id = customer_sales_pipeline
        file    = customer_sales_pipeline.py
    """
    safe_dag_id = dag_id.strip().replace("\\", "/").split("/")[-1]
    return f"{safe_dag_id}.py"


def resolve_dag_file_path(dags_dir: str, dag_id: str) -> str:
    """
    Resolve the absolute path to a DAG source file.

    Args:
        dags_dir: Directory containing DAG Python files.
        dag_id: Airflow DAG identifier.

    Returns:
        Absolute path to the expected DAG file.
    """
    file_name = build_dag_file_name(dag_id)
    return str(Path(dags_dir) / file_name)


def dag_file_exists(dag_file_path: str) -> bool:
    """Return True when the DAG source file exists."""
    return Path(dag_file_path).is_file()
