"""Functions for loading DAG source code from disk."""

from src.logging_setup import get_logger

logger = get_logger("dag_context.loader")


def load_dag_source_code(dag_file_path: str) -> str:
    """
    Load DAG Python source code from a file.

    Args:
        dag_file_path: Absolute path to the DAG .py file.

    Returns:
        Full Python source text.

    Raises:
        FileNotFoundError: If the DAG file does not exist.
    """
    with open(dag_file_path, "r", encoding="utf-8") as source_file:
        source_code = source_file.read()

    logger.info(
        "Loaded DAG source code. path=%s length=%d",
        dag_file_path,
        len(source_code),
    )
    return source_code
