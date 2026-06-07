"""Shared pytest fixtures for the incident resolution agent."""

import json
from pathlib import Path

import pytest

from src.config.settings import load_settings
from src.knowledge_base.loader import initialize_knowledge_base


@pytest.fixture(scope="session")
def project_root() -> Path:
    """Return the repository root directory."""
    return Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session")
def settings():
    """Load application settings once per test session."""
    return load_settings()


@pytest.fixture(scope="session")
def seeded_knowledge_base(settings):
    """Ensure the sample SQLite knowledge base exists for integration tests."""
    return initialize_knowledge_base(settings=settings, force_reseed=False)


@pytest.fixture
def sample_403_incident() -> dict:
    """Standard 403 IAM incident used across workflow tests."""
    return {
        "dag_id": "customer_sales_pipeline",
        "task_id": "load_to_bigquery",
        "error_message": (
            "403 Access Denied: User does not have bigquery.tables.create permission"
        ),
    }


@pytest.fixture
def sample_incident_payload(project_root) -> dict:
    """Load the ITSM-style JSON payload with field aliases."""
    payload_path = project_root / "data" / "samples" / "sample_incident.json"
    return json.loads(payload_path.read_text(encoding="utf-8"))
