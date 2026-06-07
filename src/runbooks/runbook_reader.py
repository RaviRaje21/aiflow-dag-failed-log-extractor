"""Functions for reading and parsing runbook Markdown files."""

from pathlib import Path

from src.logging_setup import get_logger

logger = get_logger("runbooks.reader")


def load_runbook_markdown(runbook_path: str) -> str:
    """
    Load runbook content from a Markdown file.

    Args:
        runbook_path: Absolute path to the runbook file.

    Returns:
        Full Markdown text.

    Raises:
        FileNotFoundError: If runbook file does not exist.
    """
    path = Path(runbook_path)
    if not path.is_file():
        raise FileNotFoundError(f"Runbook file not found: {runbook_path}")

    content = path.read_text(encoding="utf-8")
    logger.info("Loaded runbook markdown. path=%s length=%d", runbook_path, len(content))
    return content


def parse_runbook_sections(markdown_text: str) -> dict:
    """
    Split runbook Markdown into sections using level-2 headings (##).

    Example heading:
        ## Business Purpose

    Returns:
        Dictionary where keys are section titles and values are section text.
    """
    sections = {}
    current_title = None
    current_lines = []

    for line in markdown_text.splitlines():
        if line.startswith("## "):
            if current_title is not None:
                sections[current_title] = "\n".join(current_lines).strip()

            current_title = line.replace("## ", "", 1).strip()
            current_lines = []
            continue

        if current_title is not None:
            current_lines.append(line)

    if current_title is not None:
        sections[current_title] = "\n".join(current_lines).strip()

    return sections
