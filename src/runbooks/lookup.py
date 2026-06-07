"""Runbook lookup functions used by the incident resolution workflow."""

from pathlib import Path

from src.logging_setup import get_logger
from src.runbooks.mapping_reader import find_mapping_for_dag
from src.runbooks.mapping_reader import read_dag_runbook_mapping
from src.runbooks.runbook_reader import load_runbook_markdown
from src.runbooks.runbook_reader import parse_runbook_sections

logger = get_logger("runbooks.lookup")


def build_runbook_file_path(runbooks_dir: str, runbook_file: str) -> str:
    """
    Build the absolute runbook file path from directory and file name.

    Prevents accidental directory traversal by using only the file basename.
    """
    safe_file_name = runbook_file.strip().replace("\\", "/").split("/")[-1]
    return str(Path(runbooks_dir) / safe_file_name)


def lookup_runbook_by_dag_id(
    settings: dict,
    dag_id: str,
    include_full_content: bool = False,
) -> dict:
    """
    Find and load the runbook associated with a DAG ID.

    Workflow:
    1. Read mapping CSV
    2. Find row for dag_id
    3. Load runbook Markdown file
    4. Parse sections for agent-friendly output

    Args:
        settings: Application settings from load_settings().
        dag_id: Airflow DAG identifier.
        include_full_content: Include full Markdown text in response.

    Returns:
        Runbook lookup result dictionary.

    Raises:
        ValueError: If dag_id is empty or mapping is not found.
        FileNotFoundError: If mapping or runbook file is missing.
    """
    normalized_dag_id = dag_id.strip()
    if not normalized_dag_id:
        raise ValueError("dag_id cannot be empty for runbook lookup.")

    paths = settings["paths"]
    mapping_rows = read_dag_runbook_mapping(paths["dag_runbook_mapping_file"])
    mapping_row = find_mapping_for_dag(mapping_rows, normalized_dag_id)

    if mapping_row is None:
        logger.warning("No runbook mapping found for dag_id=%s", normalized_dag_id)
        raise ValueError(
            f"No runbook mapping found for DAG ID '{normalized_dag_id}'."
        )

    runbook_path = build_runbook_file_path(
        runbooks_dir=paths["runbooks_dir"],
        runbook_file=mapping_row["runbook_file"],
    )
    runbook_content = load_runbook_markdown(runbook_path)
    sections = parse_runbook_sections(runbook_content)

    result = {
        "dag_id": normalized_dag_id,
        "found": True,
        "mapping": mapping_row,
        "runbook_path": runbook_path,
        "section_names": list(sections.keys()),
        "sections": sections,
        "content_length": len(runbook_content),
        "status": "ok",
    }

    if include_full_content:
        result["runbook_content"] = runbook_content

    logger.info(
        "Runbook lookup succeeded. dag_id=%s runbook_file=%s sections=%d",
        normalized_dag_id,
        mapping_row["runbook_file"],
        len(sections),
    )
    return result
