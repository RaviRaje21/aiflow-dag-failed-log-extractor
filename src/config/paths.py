"""Functions for resolving project and data directory paths."""

from pathlib import Path


def get_project_root() -> Path:
    """
    Find the project root directory.

    We assume this file lives at:
        <project_root>/src/config/paths.py

    So the root is three levels above this file.
    """
    return Path(__file__).resolve().parents[2]


def resolve_path_from_root(relative_path: str, project_root: Path) -> Path:
    """
    Convert a relative path into an absolute path from the project root.

    Args:
        relative_path: Path relative to project root (for example, data/dags).
        project_root: Absolute path to the project root.

    Returns:
        Absolute resolved path.
    """
    return (project_root / relative_path).resolve()


def build_log_paths(project_root: Path, log_dir_name: str, log_file_name: str) -> dict:
    """
    Build absolute paths for application log files.
    """
    log_dir = resolve_path_from_root(log_dir_name, project_root)
    return {
        "log_dir": log_dir,
        "log_file_path": log_dir / log_file_name,
    }


def build_data_paths(project_root: Path, data_dir_name: str) -> dict:
    """
    Build absolute paths for all learning asset folders.

    These folders will hold sample DAGs, runbooks, mappings, and the SQLite KB.
    """
    data_dir = resolve_path_from_root(data_dir_name, project_root)

    return {
        "data_dir": data_dir,
        "dags_dir": data_dir / "dags",
        "runbooks_dir": data_dir / "runbooks",
        "mappings_dir": data_dir / "mappings",
        "knowledge_base_dir": data_dir / "knowledge_base",
        "chunks_dir": data_dir / "chunks",
        "dag_runbook_mapping_file": data_dir / "mappings" / "dag_runbook_mapping.csv",
        "knowledge_base_db_file": data_dir / "knowledge_base" / "knowledge_base.db",
        "document_chunks_file": data_dir / "chunks" / "document_chunks.json",
        "document_embeddings_file": data_dir / "chunks" / "document_embeddings.json",
        "vector_store_db_file": data_dir / "vector_store" / "vector_store.db",
    }
