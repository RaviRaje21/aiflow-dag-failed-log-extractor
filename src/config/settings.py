"""Application configuration loader and validator."""

from pathlib import Path

from dotenv import load_dotenv

from src.config.env_helpers import get_env_bool
from src.config.env_helpers import get_env_string
from src.config.google_auth import credentials_file_exists
from src.config.google_auth import is_google_auth_ready
from src.config.google_auth import read_project_id_from_credentials
from src.config.paths import build_data_paths
from src.config.paths import build_log_paths
from src.config.paths import get_project_root

ALLOWED_APP_ENVIRONMENTS = {"development", "staging", "production"}
ALLOWED_LOG_LEVELS = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}


def load_dotenv_file(project_root: Path) -> None:
    """
    Load environment variables from a .env file if it exists.

    This does not override variables already set in the shell.
    """
    env_file = project_root / ".env"
    if env_file.is_file():
        load_dotenv(env_file, override=False)


def validate_settings(settings: dict) -> None:
    """
    Validate configuration values.

    Raises:
        ValueError: When a required setting is invalid.
    """
    app_env = settings["app_env"]
    if app_env not in ALLOWED_APP_ENVIRONMENTS:
        allowed_values = ", ".join(sorted(ALLOWED_APP_ENVIRONMENTS))
        raise ValueError(
            f"Invalid APP_ENV '{app_env}'. Allowed values: {allowed_values}"
        )

    log_level = settings["log_level"]
    if log_level not in ALLOWED_LOG_LEVELS:
        allowed_values = ", ".join(sorted(ALLOWED_LOG_LEVELS))
        raise ValueError(
            f"Invalid LOG_LEVEL '{log_level}'. Allowed values: {allowed_values}"
        )

    if not settings["project_name"]:
        raise ValueError("PROJECT_NAME cannot be empty.")

    if not settings["adk"]["model"]:
        raise ValueError("ADK_MODEL cannot be empty.")


def paths_to_strings(path_map: dict) -> dict:
    """Convert Path objects to strings for JSON-safe output."""
    return {key: str(value) for key, value in path_map.items()}


def load_settings() -> dict:
    """
    Load, build, and validate all application settings.

    Configuration priority:
    1. Existing shell environment variables
    2. Values from .env file (if present)
    3. Built-in defaults

    Returns:
        A settings dictionary used across the application.
    """
    project_root = get_project_root()
    load_dotenv_file(project_root)

    data_dir_name = get_env_string("DATA_DIR", "data")
    path_map = build_data_paths(project_root, data_dir_name)

    log_dir_name = get_env_string("LOG_DIR", "logs")
    log_file_name = get_env_string("LOG_FILE_NAME", "incident_agent.log")
    log_path_map = build_log_paths(project_root, log_dir_name, log_file_name)

    credentials_path = get_env_string(
        "GOOGLE_APPLICATION_CREDENTIALS",
        "credentials/gcs-access.json",
    )
    use_vertex_ai = get_env_bool("GOOGLE_GENAI_USE_VERTEXAI", False)
    service_account_configured = credentials_file_exists(credentials_path)
    project_id = get_env_string("GOOGLE_CLOUD_PROJECT", "")
    if not project_id and service_account_configured:
        project_id = read_project_id_from_credentials(credentials_path)

    settings = {
        "project_root": str(project_root),
        "project_name": get_env_string("PROJECT_NAME", "airflow-incident-agent"),
        "app_env": get_env_string("APP_ENV", "development"),
        "log_level": get_env_string("LOG_LEVEL", "INFO").upper(),
        "paths": paths_to_strings(path_map),
        "adk": {
            "model": get_env_string("ADK_MODEL", "gemini-2.5-flash"),
            "use_vertex_ai": use_vertex_ai,
            "api_key_set": bool(get_env_string("GOOGLE_API_KEY")),
            "credentials_path": credentials_path,
            "service_account_configured": service_account_configured,
            "project_id": project_id,
            "location": get_env_string("GOOGLE_CLOUD_LOCATION", "europe-west1"),
        },
        "runtime": {
            "dry_run_default": get_env_bool("DRY_RUN_DEFAULT", True),
        },
        "rag": {
            "chunk_size": int(get_env_string("RAG_CHUNK_SIZE", "800")),
            "chunk_overlap": int(get_env_string("RAG_CHUNK_OVERLAP", "100")),
            "chunks_dir": str(path_map["chunks_dir"]),
            "document_chunks_file": str(path_map["document_chunks_file"]),
            "document_embeddings_file": str(path_map["document_embeddings_file"]),
            "embedding_model": get_env_string(
                "RAG_EMBEDDING_MODEL",
                "text-embedding-004",
            ),
            "dry_run_embedding_dimensions": int(
                get_env_string("RAG_DRY_RUN_EMBEDDING_DIMENSIONS", "64")
            ),
            "embedding_batch_size": int(
                get_env_string("RAG_EMBEDDING_BATCH_SIZE", "20")
            ),
            "vector_store_db_file": str(path_map["vector_store_db_file"]),
            "vector_search_default_limit": int(
                get_env_string("RAG_VECTOR_SEARCH_LIMIT", "5")
            ),
        },
        "logging": {
            "log_to_file": get_env_bool("LOG_TO_FILE", False),
            "log_dir": str(log_path_map["log_dir"]),
            "log_file_path": str(log_path_map["log_file_path"]),
            "log_max_bytes": int(get_env_string("LOG_MAX_BYTES", "1048576")),
            "log_backup_count": int(get_env_string("LOG_BACKUP_COUNT", "3")),
        },
    }

    settings["adk"]["auth_ready"] = is_google_auth_ready(settings)

    validate_settings(settings)
    return settings
