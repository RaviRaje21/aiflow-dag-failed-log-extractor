"""Functions for loading raw incident payloads from different input sources."""

import json
import sys
from pathlib import Path


def parse_json_text(json_text: str) -> dict:
    """
    Parse JSON text into a dictionary.

    Raises:
        ValueError: If text is empty or JSON is invalid.
    """
    normalized_text = json_text.strip()
    if not normalized_text:
        raise ValueError("Incident JSON input is empty.")

    try:
        payload = json.loads(normalized_text)
    except json.JSONDecodeError as error:
        raise ValueError(f"Invalid incident JSON: {error}") from error

    if not isinstance(payload, dict):
        raise ValueError("Incident JSON must be an object with key/value pairs.")

    return payload


def load_incident_payload_from_file(file_path: str) -> dict:
    """
    Load incident payload from a JSON file.

    Args:
        file_path: Path to a JSON incident file.

    Raises:
        FileNotFoundError: If file does not exist.
        ValueError: If JSON is invalid.
    """
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(f"Incident file not found: {file_path}")

    json_text = path.read_text(encoding="utf-8")
    return parse_json_text(json_text)


def load_incident_payload_from_stdin() -> dict:
    """
    Load incident payload JSON from standard input.

    Useful for webhook pipes and CI integrations:
        cat incident.json | python main.py --ingest-incident --incident-stdin
    """
    json_text = sys.stdin.read()
    return parse_json_text(json_text)


def build_cli_payload(dag_id: str, task_id: str, error_message: str) -> dict:
    """Build a raw payload dictionary from CLI arguments."""
    return {
        "dag_id": dag_id,
        "task_id": task_id,
        "error_message": error_message,
    }
