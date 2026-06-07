"""Load evaluation cases with expected incident outcomes."""

import json
from pathlib import Path

from src.config.paths import get_project_root


def get_default_evaluation_cases_path() -> Path:
    """Return the path to the bundled evaluation cases file."""
    return get_project_root() / "data" / "samples" / "evaluation_cases.json"


def load_evaluation_cases(cases_path: str | Path | None = None) -> list[dict]:
    """
    Load evaluation cases from JSON.

    Each case defines an incident input and expected workflow outcomes.
    """
    path = Path(cases_path) if cases_path else get_default_evaluation_cases_path()
    if not path.is_file():
        raise FileNotFoundError(f"Evaluation cases file not found: {path}")

    with path.open("r", encoding="utf-8") as cases_file:
        cases = json.load(cases_file)

    if not isinstance(cases, list) or not cases:
        raise ValueError("Evaluation cases file must contain a non-empty list.")

    for case in cases:
        if "case_id" not in case or "incident" not in case or "expected" not in case:
            raise ValueError(
                "Each evaluation case must include case_id, incident, and expected."
            )

    return cases
