"""Functions for reading DAG-to-runbook mapping CSV files."""

import csv
from pathlib import Path

from src.logging_setup import get_logger

logger = get_logger("mappings.reader")

REQUIRED_MAPPING_COLUMNS = [
    "dag_id",
    "runbook_file",
    "owner_team",
    "priority",
]


def read_dag_runbook_mapping(mapping_file_path: str) -> list:
    """
    Read all rows from the DAG-to-runbook mapping CSV file.

    Args:
        mapping_file_path: Absolute path to dag_runbook_mapping.csv.

    Returns:
        List of mapping dictionaries.

    Raises:
        FileNotFoundError: If mapping file does not exist.
        ValueError: If required columns are missing.
    """
    mapping_path = Path(mapping_file_path)
    if not mapping_path.is_file():
        raise FileNotFoundError(f"Mapping file not found: {mapping_file_path}")

    with mapping_path.open("r", encoding="utf-8", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        fieldnames = reader.fieldnames or []
        missing_columns = [
            column for column in REQUIRED_MAPPING_COLUMNS if column not in fieldnames
        ]
        if missing_columns:
            joined_columns = ", ".join(missing_columns)
            raise ValueError(f"Mapping file missing required columns: {joined_columns}")

        rows = []
        for row in reader:
            rows.append(normalize_mapping_row(row))

    logger.info("Loaded DAG runbook mappings. count=%d", len(rows))
    return rows


def normalize_mapping_row(row: dict) -> dict:
    """Normalize one CSV row into a clean mapping dictionary."""
    return {
        "dag_id": row["dag_id"].strip(),
        "runbook_file": row["runbook_file"].strip(),
        "owner_team": row["owner_team"].strip(),
        "priority": row["priority"].strip(),
    }


def find_mapping_for_dag(mapping_rows: list, dag_id: str) -> dict:
    """
    Find one mapping row for a DAG ID.

    Returns:
        Mapping dictionary if found, otherwise None.
    """
    normalized_dag_id = dag_id.strip()
    for row in mapping_rows:
        if row["dag_id"] == normalized_dag_id:
            return row
    return None
