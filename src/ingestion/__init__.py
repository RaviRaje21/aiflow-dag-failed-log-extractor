"""Incident ingestion package."""

from src.ingestion.ingest import ingest_incident_from_cli
from src.ingestion.ingest import ingest_incident_from_file
from src.ingestion.ingest import ingest_incident_from_payload
from src.ingestion.ingest import ingest_incident_from_stdin

__all__ = [
    "ingest_incident_from_cli",
    "ingest_incident_from_file",
    "ingest_incident_from_stdin",
    "ingest_incident_from_payload",
]
