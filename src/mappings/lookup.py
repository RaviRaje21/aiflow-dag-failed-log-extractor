"""DAG mapping lookup functions for the incident resolution workflow."""

from pathlib import Path

from src.logging_setup import get_logger
from src.mappings.reader import find_mapping_for_dag
from src.mappings.reader import read_dag_runbook_mapping

logger = get_logger("mappings.lookup")


def get_mapping_file_path(settings: dict) -> str:
    """Return configured path to dag_runbook_mapping.csv."""
    return settings["paths"]["dag_runbook_mapping_file"]


def load_mapping_rows(settings: dict) -> list:
    """Load all mapping rows using application settings."""
    mapping_file_path = get_mapping_file_path(settings)
    return read_dag_runbook_mapping(mapping_file_path)


def build_runbook_path(settings: dict, runbook_file: str) -> str:
    """Build absolute runbook path from configured runbooks directory."""
    safe_file_name = runbook_file.strip().replace("\\", "/").split("/")[-1]
    return str(Path(settings["paths"]["runbooks_dir"]) / safe_file_name)


def enrich_mapping_row(settings: dict, mapping_row: dict) -> dict:
    """
    Add helper fields to one mapping row.

    Enriched fields help agents without loading the full runbook.
    """
    runbook_path = build_runbook_path(settings, mapping_row["runbook_file"])
    runbook_exists = Path(runbook_path).is_file()

    return {
        **mapping_row,
        "runbook_path": runbook_path,
        "runbook_exists": runbook_exists,
    }


def filter_mappings_by_owner_team(mapping_rows: list, owner_team: str) -> list:
    """Return mappings that match the owner team."""
    normalized_team = owner_team.strip().lower()
    return [
        row for row in mapping_rows
        if row["owner_team"].strip().lower() == normalized_team
    ]


def filter_mappings_by_priority(mapping_rows: list, priority: str) -> list:
    """Return mappings that match the priority value (for example, P1)."""
    normalized_priority = priority.strip().upper()
    return [
        row for row in mapping_rows
        if row["priority"].strip().upper() == normalized_priority
    ]


def search_mappings(mapping_rows: list, query_text: str) -> list:
    """
    Search mappings by dag_id, runbook file, owner team, or priority.

    Uses simple case-insensitive substring matching.
    """
    normalized_query = query_text.strip().lower()
    if not normalized_query:
        raise ValueError("Mapping search query cannot be empty.")

    results = []
    for row in mapping_rows:
        searchable_text = " ".join([
            row["dag_id"],
            row["runbook_file"],
            row["owner_team"],
            row["priority"],
        ]).lower()

        if normalized_query in searchable_text:
            results.append(row)

    return results


def get_mapping_stats(mapping_rows: list) -> dict:
    """Build summary statistics from mapping rows."""
    owner_team_counts = {}
    priority_counts = {}

    for row in mapping_rows:
        owner_team = row["owner_team"]
        priority = row["priority"]

        owner_team_counts[owner_team] = owner_team_counts.get(owner_team, 0) + 1
        priority_counts[priority] = priority_counts.get(priority, 0) + 1

    return {
        "total_mappings": len(mapping_rows),
        "owner_team_counts": owner_team_counts,
        "priority_counts": priority_counts,
    }


def lookup_mapping_by_dag_id(settings: dict, dag_id: str) -> dict:
    """
    Lookup one DAG mapping row by DAG ID.

    This tool returns metadata only. It does not load runbook content.
    Use runbook lookup (Step 5) when you need the full runbook text.

    Raises:
        ValueError: If dag_id is empty or mapping is not found.
    """
    normalized_dag_id = dag_id.strip()
    if not normalized_dag_id:
        raise ValueError("dag_id cannot be empty for mapping lookup.")

    mapping_rows = load_mapping_rows(settings)
    mapping_row = find_mapping_for_dag(mapping_rows, normalized_dag_id)

    if mapping_row is None:
        logger.warning("No mapping found for dag_id=%s", normalized_dag_id)
        raise ValueError(
            f"No mapping found for DAG ID '{normalized_dag_id}'."
        )

    enriched_row = enrich_mapping_row(settings, mapping_row)
    logger.info(
        "Mapping lookup succeeded. dag_id=%s owner_team=%s priority=%s",
        normalized_dag_id,
        enriched_row["owner_team"],
        enriched_row["priority"],
    )

    return {
        "dag_id": normalized_dag_id,
        "found": True,
        "mapping": enriched_row,
        "mapping_file": get_mapping_file_path(settings),
        "status": "ok",
    }


def list_dag_mappings(
    settings: dict,
    owner_team: str = "",
    priority: str = "",
    search_query: str = "",
) -> dict:
    """
    List DAG mappings with optional filters.

    Args:
        settings: Application settings from load_settings().
        owner_team: Optional owner team filter.
        priority: Optional priority filter (P1, P2, etc.).
        search_query: Optional free-text search query.

    Returns:
        Dictionary with mapping rows and filter details.
    """
    mapping_rows = load_mapping_rows(settings)
    filtered_rows = mapping_rows

    applied_filters = {}

    if owner_team.strip():
        filtered_rows = filter_mappings_by_owner_team(filtered_rows, owner_team)
        applied_filters["owner_team"] = owner_team.strip()

    if priority.strip():
        filtered_rows = filter_mappings_by_priority(filtered_rows, priority)
        applied_filters["priority"] = priority.strip()

    if search_query.strip():
        filtered_rows = search_mappings(filtered_rows, search_query)
        applied_filters["search_query"] = search_query.strip()

    enriched_rows = [enrich_mapping_row(settings, row) for row in filtered_rows]

    logger.info(
        "Listed DAG mappings. total=%d filtered=%d",
        len(mapping_rows),
        len(enriched_rows),
    )

    return {
        "mapping_file": get_mapping_file_path(settings),
        "total_mappings": len(mapping_rows),
        "filtered_count": len(enriched_rows),
        "applied_filters": applied_filters,
        "mappings": enriched_rows,
        "status": "ok",
    }


def get_dag_mapping_stats(settings: dict) -> dict:
    """Return mapping file path and summary statistics."""
    mapping_rows = load_mapping_rows(settings)
    stats = get_mapping_stats(mapping_rows)

    return {
        "mapping_file": get_mapping_file_path(settings),
        "stats": stats,
        "status": "ok",
    }
