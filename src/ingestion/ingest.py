"""Main incident ingestion functions."""

from datetime import datetime
from datetime import timezone
import uuid

from src.ingestion.loaders import build_cli_payload
from src.ingestion.loaders import load_incident_payload_from_file
from src.ingestion.loaders import load_incident_payload_from_stdin
from src.ingestion.normalize import extract_metadata
from src.ingestion.normalize import extract_required_fields
from src.logging_setup import get_logger
from src.orchestrator.incident_input import validate_incident_input

logger = get_logger("ingestion")


def generate_incident_id() -> str:
    """Create a unique incident identifier for tracing through the workflow."""
    return str(uuid.uuid4())


def get_utc_timestamp() -> str:
    """Return current UTC timestamp in ISO format."""
    return datetime.now(timezone.utc).isoformat()


def ingest_incident_from_payload(raw_payload: dict, source: str) -> dict:
    """
    Normalize and validate one raw incident payload.

    This is the core ingestion function used by all input sources.

    Args:
        raw_payload: Raw incident dictionary from any source.
        source: Input source label (cli, json_file, json_stdin, dict).

    Returns:
        Standardized incident dictionary.

    Raises:
        ValueError: If required fields are missing or invalid.
    """
    required_fields = extract_required_fields(raw_payload)
    validated_incident = validate_incident_input(
        dag_id=required_fields["dag_id"],
        task_id=required_fields["task_id"],
        error_message=required_fields["error_message"],
    )

    metadata = extract_metadata(raw_payload)
    incident_id = generate_incident_id()
    ingested_at = get_utc_timestamp()

    incident = {
        "incident_id": incident_id,
        "dag_id": validated_incident["dag_id"],
        "task_id": validated_incident["task_id"],
        "error_message": validated_incident["error_message"],
        "source": source,
        "ingested_at": ingested_at,
        "metadata": metadata,
        "status": "ingested",
    }

    logger.info(
        "Incident ingested. incident_id=%s source=%s dag_id=%s task_id=%s",
        incident_id,
        source,
        incident["dag_id"],
        incident["task_id"],
    )
    return incident


def ingest_incident_from_cli(dag_id: str, task_id: str, error_message: str) -> dict:
    """Ingest incident from CLI arguments."""
    raw_payload = build_cli_payload(dag_id, task_id, error_message)
    return ingest_incident_from_payload(raw_payload, source="cli")


def ingest_incident_from_file(file_path: str) -> dict:
    """Ingest incident from a JSON file."""
    raw_payload = load_incident_payload_from_file(file_path)
    return ingest_incident_from_payload(raw_payload, source="json_file")


def ingest_incident_from_stdin() -> dict:
    """Ingest incident JSON from stdin."""
    raw_payload = load_incident_payload_from_stdin()
    return ingest_incident_from_payload(raw_payload, source="json_stdin")
