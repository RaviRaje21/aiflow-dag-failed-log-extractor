"""Google Cloud and GenAI authentication helpers."""

from pathlib import Path

from google import genai
from google.oauth2 import service_account

from src.config.paths import get_project_root

GOOGLE_CLOUD_SCOPE = "https://www.googleapis.com/auth/cloud-platform"


def resolve_credentials_path(credentials_path: str) -> str:
    """
    Resolve a credentials file path relative to the project root.

    Args:
        credentials_path: Absolute or project-relative credentials path.

    Returns:
        Absolute path to the credentials JSON file.
    """
    path = Path(credentials_path)
    if path.is_file():
        return str(path.resolve())

    project_relative_path = get_project_root() / credentials_path
    if project_relative_path.is_file():
        return str(project_relative_path.resolve())

    return credentials_path


def credentials_file_exists(credentials_path: str) -> bool:
    """Return True when the service account JSON file exists."""
    if not credentials_path.strip():
        return False
    return Path(resolve_credentials_path(credentials_path)).is_file()


def build_service_account_credentials(credentials_path: str):
    """Load Google service account credentials from a JSON key file."""
    resolved_path = resolve_credentials_path(credentials_path)
    return service_account.Credentials.from_service_account_file(
        resolved_path,
        scopes=[GOOGLE_CLOUD_SCOPE],
    )


def read_project_id_from_credentials(credentials_path: str) -> str:
    """Read project_id from a service account JSON file."""
    import json

    resolved_path = resolve_credentials_path(credentials_path)
    with Path(resolved_path).open("r", encoding="utf-8") as credentials_file:
        credentials_data = json.load(credentials_file)
    return credentials_data.get("project_id", "")


def is_google_auth_ready(settings: dict) -> bool:
    """Return True when API key or Vertex service account auth is configured."""
    adk_settings = settings["adk"]
    if adk_settings.get("api_key_set"):
        return True

    return bool(
        adk_settings.get("use_vertex_ai")
        and adk_settings.get("service_account_configured")
        and adk_settings.get("project_id")
        and adk_settings.get("location")
    )


def build_genai_client(settings: dict) -> genai.Client:
    """
    Create a Google GenAI client using API key or Vertex service account.

    Priority:
    1. Vertex AI service account when GOOGLE_GENAI_USE_VERTEXAI=true
    2. Gemini API key via GOOGLE_API_KEY
    """
    adk_settings = settings["adk"]

    if adk_settings.get("use_vertex_ai"):
        if not adk_settings.get("service_account_configured"):
            raise ValueError(
                "Vertex AI mode requires GOOGLE_APPLICATION_CREDENTIALS "
                "pointing to a valid service account JSON file."
            )

        credentials = build_service_account_credentials(
            adk_settings["credentials_path"]
        )
        return genai.Client(
            vertexai=True,
            project=adk_settings["project_id"],
            location=adk_settings["location"],
            credentials=credentials,
        )

    if adk_settings.get("api_key_set"):
        import os

        return genai.Client(api_key=os.getenv("GOOGLE_API_KEY"))

    raise ValueError(
        "Google auth is not configured. Set GOOGLE_API_KEY or enable "
        "Vertex AI with GOOGLE_APPLICATION_CREDENTIALS."
    )
