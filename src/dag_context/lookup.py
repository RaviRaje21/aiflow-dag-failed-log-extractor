"""DAG context retrieval functions for the incident resolution workflow."""

from src.dag_context.file_resolver import build_dag_file_name
from src.dag_context.file_resolver import dag_file_exists
from src.dag_context.file_resolver import resolve_dag_file_path
from src.dag_context.parser import extract_dag_context_from_source
from src.dag_context.source_loader import load_dag_source_code
from src.logging_setup import get_logger

logger = get_logger("dag_context.lookup")


def retrieve_dag_context(
    settings: dict,
    dag_id: str,
    task_id: str = "",
    include_full_source: bool = False,
    context_lines: int = 20,
) -> dict:
    """
    Retrieve DAG source context for incident analysis.

    Workflow:
    1. Resolve DAG file path from dag_id
    2. Load Python source code
    3. Parse tasks, groups, dependencies, and metadata
    4. Optionally focus on one failed task

    Args:
        settings: Application settings from load_settings().
        dag_id: Airflow DAG identifier.
        task_id: Optional failed task identifier.
        include_full_source: Include full Python source in response.
        context_lines: Lines of source around focused task.

    Returns:
        Structured DAG context result.

    Raises:
        ValueError: If dag_id is empty.
        FileNotFoundError: If DAG source file does not exist.
    """
    normalized_dag_id = dag_id.strip()
    if not normalized_dag_id:
        raise ValueError("dag_id cannot be empty for DAG context retrieval.")

    dags_dir = settings["paths"]["dags_dir"]
    dag_file_path = resolve_dag_file_path(dags_dir, normalized_dag_id)
    expected_file_name = build_dag_file_name(normalized_dag_id)

    if not dag_file_exists(dag_file_path):
        logger.warning(
            "DAG source file not found. dag_id=%s expected_file=%s",
            normalized_dag_id,
            expected_file_name,
        )
        raise FileNotFoundError(
            f"DAG source file not found for '{normalized_dag_id}'. "
            f"Expected file: {expected_file_name}"
        )

    source_code = load_dag_source_code(dag_file_path)
    parsed_context = extract_dag_context_from_source(
        source_code=source_code,
        task_id=task_id,
        context_lines=context_lines,
    )

    result = {
        "dag_id": normalized_dag_id,
        "dag_file_path": dag_file_path,
        "dag_file_name": expected_file_name,
        "found": True,
        "context": parsed_context,
        "status": "ok",
    }

    if task_id.strip():
        focused_task = parsed_context.get("focused_task", {})
        if not focused_task.get("found", False):
            logger.warning(
                "Focused task not found in DAG source. dag_id=%s task_id=%s",
                normalized_dag_id,
                task_id,
            )
            result["warning"] = (
                f"Task '{task_id.strip()}' was not found in DAG source code."
            )

    if include_full_source:
        result["source_code"] = source_code

    logger.info(
        "DAG context retrieved. dag_id=%s task_count=%d focused_task=%s",
        normalized_dag_id,
        parsed_context["task_count"],
        task_id.strip() or "none",
    )
    return result
