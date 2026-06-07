"""Functions for normalizing raw incident payloads."""

from src.ingestion.schema import FIELD_ALIASES
from src.ingestion.schema import OPTIONAL_METADATA_FIELDS


def pick_first_present_value(raw_payload: dict, alias_list: list) -> str:
    """
    Return the first non-empty value found using a list of possible field names.
    """
    for field_name in alias_list:
        if field_name not in raw_payload:
            continue

        value = raw_payload[field_name]
        if value is None:
            continue

        text_value = str(value).strip()
        if text_value:
            return text_value

    return ""


def extract_required_fields(raw_payload: dict) -> dict:
    """
    Map alias field names to standard incident field names.

    Args:
        raw_payload: Raw JSON object from ITSM, webhook, or file.

    Returns:
        Dictionary with dag_id, task_id, and error_message.
    """
    return {
        "dag_id": pick_first_present_value(raw_payload, FIELD_ALIASES["dag_id"]),
        "task_id": pick_first_present_value(raw_payload, FIELD_ALIASES["task_id"]),
        "error_message": pick_first_present_value(
            raw_payload,
            FIELD_ALIASES["error_message"],
        ),
    }


def extract_metadata(raw_payload: dict) -> dict:
    """
    Extract optional metadata fields when present.

    Metadata is preserved for logging, tracing, and future ITSM integration.
    """
    metadata = {}
    for field_name in OPTIONAL_METADATA_FIELDS:
        if field_name not in raw_payload:
            continue

        value = raw_payload[field_name]
        if value is None:
            continue

        metadata[field_name] = value

    return metadata
